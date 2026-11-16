#!/usr/bin/env python3
"""Make the Triangel-family LLC prefetchers multi-core safe (added 2026-11-14).

Applied to triangel_cfg, triangel_odmr and triangel_hk. Every change is a no-op on core 0, so a
1-core build behaves exactly as before:
  * core-tagged PC: the demand PC is XORed with cpu * golden-ratio constant before any use, so the
    training table, utility signatures, Mockingjay and Hawkeye predictors never mix two cores' PCs
    (cpu 0 -> unchanged). Training therefore only pairs misses of the same core and PC.
  * ROI per requesting core: warmup_complete[cpu] && !simulation_complete[cpu] when NUM_CPUS > 1,
    matching ChampSim's per-core ROI statistics (cores keep running until the slowest finishes).
  * per-core statistics g_st[NUM_CPUS]; totals print in the old format, then one line per core.
  * final_stats prints once (ChampSim calls it twice when NUM_CPUS > 1).
  * oracle / oracle_reuse / util_oracle / diag / prof / profiling runs are refused when
    NUM_CPUS > 1: their recorded futures and profiles are single-trace and keyed by physical line.
Usage: patch_multicore.py prefetcher/X.llc_pref ...   (writes X.llc_pref.pre_mc backups)
"""
import shutil
import sys

STATS_ADD = """
    void add(const Stats& o)
    {
        metadata_lookups += o.metadata_lookups;
        metadata_hits += o.metadata_hits;
        prefetches_issued += o.prefetches_issued;
        useful_prefetches += o.useful_prefetches;
        bypasses += o.bypasses;
        orphaned_hits += o.orphaned_hits;
        redundant += o.redundant;
        wasted += o.wasted;
    }
"""

HELPERS = """Stats g_st[NUM_CPUS]; // per requesting core (multi-core patch)
uint32_t g_cpu = 0;    // core of the call being handled

// Multi-core: hash the core into the PC so per-PC state never mixes cores. cpu 0 -> pc unchanged.
inline uint64_t core_pc(uint64_t pc, uint32_t c) { return pc ^ (static_cast<uint64_t>(c) * 0x9E3779B97F4A7C15ULL); }

// ROI of the requesting core; with several cores also stop counting once that core has finished.
inline bool in_roi(uint32_t c) { return NUM_CPUS == 1 ? warmup_complete[c] != 0 : (warmup_complete[c] && !simulation_complete[c]); }
"""

MC_GUARD = """    if (NUM_CPUS > 1 && (g_need_future || g_oracle_reuse || g_prof || g_prof_out)) {
        cout << "oracle, oracle_reuse, util_oracle, TRIANGEL_DIAG and prof are single-core only" << endl;
        std::exit(1);
    }
"""

FINAL_HEAD = """void CACHE::llc_prefetcher_final_stats()
{
    static bool printed = false; // ChampSim calls this twice with several cores
    if (printed)
        return;
    printed = true;
    Stats g_stats;
    for (uint32_t c = 0; c < NUM_CPUS; ++c)
        g_stats.add(g_st[c]);
"""

PER_CORE = """    cout << "  HIT_UTILITY_GAP: " << (hit_rate - utility) << " percentage_points" << endl;
    if (NUM_CPUS > 1)
        for (uint32_t c = 0; c < NUM_CPUS; ++c)
            cout << "  CORE " << c << " METADATA_LOOKUPS: " << g_st[c].metadata_lookups
                 << " METADATA_HITS: " << g_st[c].metadata_hits
                 << " PREFETCHES_ISSUED: " << g_st[c].prefetches_issued
                 << " USEFUL_PREFETCHES: " << g_st[c].useful_prefetches
                 << " BYPASSES: " << g_st[c].bypasses
                 << " REDUNDANT: " << g_st[c].redundant
                 << " WASTED: " << g_st[c].wasted << endl;
"""


def sub1(s, old, new):
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected exactly one {old!r}, found {n}")
    return s.replace(old, new)


def patch(path):
    s = open(path).read()
    if "core_pc(" in s:
        print(f"{path}: already patched")
        return
    shutil.copyfile(path, path + ".pre_mc")
    head, sep, tail = s.partition("void CACHE::llc_prefetcher_final_stats()\n{\n")
    if not sep:
        raise SystemExit("final_stats not found")

    head = sub1(head, "    uint64_t wasted = 0;          // prefetched line evicted before any demand use\n",
                "    uint64_t wasted = 0;          // prefetched line evicted before any demand use\n" + STATS_ADD)
    head = sub1(head, "Stats g_stats;\n", HELPERS)
    head = head.replace("g_stats.", "g_st[g_cpu].")
    head = sub1(head, "    if (g_sets == 0 || (g_sets & (g_sets - 1))) {\n",
                MC_GUARD + "    if (g_sets == 0 || (g_sets & (g_sets - 1))) {\n")
    head = sub1(head,
                "uint32_t CACHE::llc_prefetcher_operate(uint64_t addr, uint64_t ip, uint8_t cache_hit,\n"
                "                                        uint8_t type, uint32_t metadata_in)\n{\n"
                "    const bool roi = warmup_complete[cpu];\n",
                "uint32_t CACHE::llc_prefetcher_operate(uint64_t addr, uint64_t ip_raw, uint8_t cache_hit,\n"
                "                                        uint8_t type, uint32_t metadata_in)\n{\n"
                "    g_cpu = cpu;\n"
                "    const uint64_t ip = core_pc(ip_raw, cpu);\n"
                "    const bool roi = in_roi(cpu);\n")
    if head.count("prefetch_line_xpage(ip, ") != 2:
        raise SystemExit("expected two prefetch_line_xpage(ip, ...) calls")
    head = head.replace("prefetch_line_xpage(ip, ", "prefetch_line_xpage(ip_raw, ")
    head = sub1(head, "                                           uint32_t metadata_in)\n{\n",
                "                                           uint32_t metadata_in)\n{\n    g_cpu = cpu;\n")
    head = sub1(head, "        if (warmup_complete[cpu])\n", "        if (in_roi(cpu))\n")
    if "warmup_complete" in head.replace("warmup_complete[c] != 0", "").replace("(warmup_complete[c] &&", ""):
        raise SystemExit("unhandled warmup_complete use")

    tail = sub1(tail, '    cout << "  HIT_UTILITY_GAP: " << (hit_rate - utility) << " percentage_points" << endl;\n',
                PER_CORE)
    open(path, "w").write(head + FINAL_HEAD + tail)
    print(f"{path}: patched")


for p in sys.argv[1:]:
    patch(p)
