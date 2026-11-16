# Project guide: utility-aware metadata replacement for temporal prefetchers

This file orients anyone (human or AI agent) who opens this repository cold. It says what the
project is, what was found, where everything lives, how to build and run it, and which traps
have already cost time. Read it before changing code or re-running experiments.

ACA (Advanced Computer Architecture) course project, **group G4**. Older documents
(`docs/problem_statement/ACA_PS.pdf`, `reports/Triangel_Stage1_Integration_Report.pdf`) say
"G7"; that label is wrong.

## 1. The project in one paragraph

Temporal prefetchers (Triage, Triangel and similar) store learned address pairs "trigger A ->
target B" in an on-chip metadata table. The table is small, so its replacement policy decides
what the prefetcher can remember. Existing policies (SRRIP, Mockingjay, Hawkeye) keep entries
that are *hit* often. This project asks whether that is the right objective, or whether the
table should keep entries whose prefetches are *useful* (they remove a demand miss). We built a
Triangel-style LLC temporal prefetcher in ChampSim, attributed every useful prefetch back to
the entry that issued it, measured the mismatch, built a future-knowing utility oracle as an
upper bound, and then built and evaluated practical utility-aware policies on one core and on
four cores sharing the table.

## 2. Read these first

| Order | File | Why |
| --- | --- | --- |
| 1 | `docs/ACA_Project_Report_G4.pdf` | The final report (34 pages, 2026-11-15). Chapter 1 = summary, Chapter 13 = all results in one table, Chapter 14 = lessons, Appendix B = how to reproduce. Every number in it was recomputed from the raw outputs in `results_*/`. |
| 2 | `docs/problem_statement/ACA_Revised_PS_v2.md` | The latest problem statement: research questions, phases, go/no-go gates. `ACA_Revised_PS.md/.pdf` is the earlier revision and `ACA_PS.pdf` the original. |
| 3 | `results_*/NOTES.md` | Lab notebooks, one per experiment family: method, validation, results and caveats, in the order the work was done. See section 6. |
| 4 | `prefetcher/triangel_cfg.llc_pref` | The main prefetcher. All later variants are copies of it with one feature added. |

`docs/report_src/` holds the report's HTML source, the chart scripts and `data.json` (all
parsed results). To rebuild the PDF, render `report.html` with headless Chrome
(`--print-to-pdf --no-pdf-header-footer`). The chart scripts need matplotlib in a virtualenv.
`collect.py` and `figs_mc.py` hard-code the author's absolute path (see section 8).

## 3. Headline results

All numbers are IPC gains over SRRIP with a 4,096-entry table (256 sets x 16 ways). "42
points" means 10 DPC-3 traces x up to 5 windows of 100M instructions each, averaged by
geometric mean.

- **Hit count is not utility.** Under SRRIP, 96% of metadata hits come from entries that never
  produce a useful prefetch. Spearman rho between hits and utility is 0.21 (SRRIP) and 0.30
  (Mockingjay), pooled over 10 traces.
- **SRRIP = no prefetching** at this size (+0.009%).
- **Oracle (upper bound): +1.35%**, against Mockingjay +0.36%. For Mockingjay's IPC the oracle
  needs roughly half the table. Mockingjay's bypass contributes nothing; its gain comes from
  eviction.
- **Practical, profile-free policies:** ODMR +0.45%, reuse x utility (`mj_util`) +0.43%,
  utility predictor (`util_sampled`, 16 shadow ways, BRRIP insertion) +0.40%. All tie or
  slightly beat Mockingjay. They recover only about 30% of the oracle's lead, because the
  sampled shadow can observe reuse but not utility.
- **The six traces where the policy matters** (window 0): mj_util +0.79%, util +0.68%, ODMR
  +0.66%, Hawkeye +0.65%, Mockingjay +0.49%, oracle +1.88%.
- **Table size decides everything.** With 262,144 entries, plain SRRIP gains up to +61% over no
  prefetching (sphinx3). Utility-aware policies matter most just below a workload's metadata
  working set: sphinx3 at 16K entries, oracle +16.9%, ODMR +13.2%, Mockingjay +12.4%.
- **Four cores sharing the LLC and the table** (6 mixes, weighted speedup over SRRIP):
  util_sampled +1.09%, ODMR +1.06%, mj_util +1.02%, Mockingjay +0.47%. Sharing helps the utility
  policies because hit-based policies let a program with useless metadata (mcf) crowd out the
  others.

## 4. Repository map

This is a fork of the 2021 ChampSim release; `README.md` is the unchanged stock ChampSim README.
Files added or changed by this project:

| Path | What it is |
| --- | --- |
| `src/cache.cc`, `inc/cache.h` | Two simulator changes: `prefetch_line_xpage()`, a prefetch path without the same-4 KB-page restriction (temporal targets are arbitrary addresses), and reporting of LLC prefetches that carry metadata back to the LLC prefetcher, so redundant prefetches can be counted. |
| `build_champsim.sh` | Portable `NUM_CPUS` sed (the original pattern was GNU-only; see section 8). `build_champsim.sh.pre_mc` is the version before that fix. |
| `prefetcher/*.llc_pref` | The prefetchers, listed in section 5. |
| `prefetcher/*.pre_mc`, `*.pre_prof` | Source before the multi-core patch and before the Prophet-style policy. Kept for regression checks; the report cites them. |
| `bin/` | Built binaries (macOS arm64). `bin_pre_multicore/` holds the binaries from before the multi-core patch (and the stock 4-core no-prefetch binary). `bin_samepage_backup/` holds the Stage 1 same-page binaries. |
| `scripts/patch_multicore.py`, `build_mc.sh`, `regress_mc.sh` | Multi-core patch, sequential build of the multi-core binaries, and a check that 1-core output is unchanged. |
| `scripts/generate_report.py`, `plot_hit_utility*.py` | Stage 1 reporting and plots. |
| `results_*/` | Raw simulator outputs, job lists, run scripts, summarisers and NOTES.md (section 6). |
| `reports/Triangel_Stage1_Integration_Report.pdf` | Early Stage 1 report. Superseded; label says G7. |
| `docs/` | Final report, problem statements and report source. |
| `dpc3_traces` | Symlink to `../dpc3_traces`, outside the repo (section 7). |

## 5. Prefetchers, policies and run-time options

Every Triangel-style prefetcher trains per PC on LLC misses only: a 1,024-entry table holds each
load PC's last miss, and when that PC misses again on line B the pair (A -> B) is stored. On
every LLC demand access, a hit on trigger A prefetches B into the LLC (degree 1 by default).
Per-entry counters record hits and useful prefetches. At the end of a run, the stats block
`LLC Triangel metadata utility` prints `METADATA_LOOKUPS`, `METADATA_HITS`, `PREFETCHES_ISSUED`,
`USEFUL_PREFETCHES`, `ORPHANED_HITS`, `METADATA_BYPASSES` (and more in later variants).

| Source | Binary suffix | Adds | Status |
| --- | --- | --- | --- |
| `triangel.llc_pref`, `triangel_srrip.llc_pref` | `triangel`, `triangel_srrip` | Stage 1 prefetcher (Mockingjay / SRRIP), per-entry CSV of hits and utility | Stage 1 |
| `triangel_cfg.llc_pref` | `triangel_cfg` | **Main prefetcher.** All policies below, chosen at run time | Used for most results |
| `triangel_hk.llc_pref` | `triangel_hk` | `hawkeye` (CRC-2-faithful Triage port) and `mj_util` (reuse x utility) | Reported |
| `triangel_odmr.llc_pref` | `triangel_odmr` | `odmr`, `odmr_util` (Outcome-Driven Metadata Replacement, this project's own policy) | Reported |
| `triangel_flt.llc_pref` | `triangel_flt` | Triangel ReuseConf/PatternConf training filters (`TRIANGEL_FILTER=1`) | Reported |
| `markov_glb.llc_pref` | `markov_glb` | Global-history Markov, two successors (stand-in for "ICP", see section 9) | Reported |
| `triangel_pd.llc_pref` | `triangel_pd` | Density-based Prophet-style hints | Reported |
| `triangel_hkv.llc_pref` | `triangel_hkv` | First Hawkeye port (not CRC-2-faithful) | Not reported |
| `triangel_dbg.llc_pref` | `triangel_dbg` | Debug copy used while validating the oracle (`results_oracle/dbg`) | Not reported |
| `record.llc_pref` | `record` | Records the no-prefetch LLC demand stream to `LLC_STREAM_OUT` for the offline oracle | Tool |

Each variant was checked to give byte-identical output to `triangel_cfg` when its new options
are off. Options are environment variables:

| Variable | Meaning |
| --- | --- |
| `TRIANGEL_POLICY` | `srrip` (default), `mj`, `mj_nobypass`, `oracle`, `oracle_reuse`, `util`, `util_nobypass`, `util_sampled`, `util_sampled_nobypass`, `util_dual`, `util_dual_nobypass`, `util_oracle`, `prof`; plus `hawkeye`, `mj_util` (triangel_hk) and `odmr`, `odmr_util` (triangel_odmr) |
| `TRIANGEL_SETS` | Table sets (x 16 ways). 256 = 4,096 entries, the default size in the report |
| `TRIANGEL_SHADOW_WAYS`, `TRIANGEL_SHADOW_STRIDE` | Sampled-shadow size and sampling stride for the `util_sampled` predictor |
| `TRIANGEL_LONG_WAYS`, `TRIANGEL_LONG_STRIDE` | The second (long) shadow for `util_dual` |
| `TRIANGEL_INSERT=brrip` | BRRIP-style insertion for the utility predictors. **Final predictor = `util_sampled` + `TRIANGEL_SHADOW_WAYS=16` + `TRIANGEL_INSERT=brrip`** |
| `TRIANGEL_DEGREE` | Chained prefetch degree (Triage-style = 4) |
| `ORACLE_FUTURE` | Future file for `oracle` (and `util_oracle`, `TRIANGEL_DIAG`). Must match the trace and skip of the run |
| `ORACLE_REUSE` | Reuse file for `oracle_reuse` (Belady over all lookups; the control oracle) |
| `TRIANGEL_PROFILE`, `TRIANGEL_PROFILE_OUT`, `TRIANGEL_PROF_ELACC` | Prophet-style `prof` policy: read or write a per-PC profile; insertion-hint accuracy threshold (default 0.01, an assumption) |
| `TRIANGEL_PROF_METRIC=density` | `prof` hints from useful prefetches per inserted entry instead of accuracy (triangel_pd only) |
| `TRIANGEL_DIAG` | Diagnostic output comparing the predictor's labels with the oracle's (needs `ORACLE_FUTURE`) |
| `TRIANGEL_FILTER=1` | Triangel training filters (triangel_flt only) |
| `TRIANGEL_TRAIN=global`, `TRIANGEL_TARGETS=2` | Global Markov training with two successors (markov_glb only) |
| `TRIANGEL_HK_EVICT_TRAIN` | Hawkeye training-on-eviction option (triangel_hk only) |
| `LLC_STREAM_OUT` | Output path for `record` |

## 6. Experiments and where their results are

Each directory holds the run script(s), the job list, raw outputs (`<config>/skip<K>/<trace>.txt`),
a summariser (`python3 summarize*.py`) and, for most, a `NOTES.md`. Read the notes before
re-running anything.

| Directory | Report chapter | Contents |
| --- | --- | --- |
| `results_mj_vs_srrip/` | 5 (old) | First Stage 1 runs with **same-page** prefetching. Superseded by `results_xpage/`; its analysis scripts (`correlation.py`) are still used |
| `results_xpage/` | 5 | Stage 1 per-entry hit/utility CSVs with cross-page prefetching (the numbers in the report) |
| `results_mj/` | 6 | Mockingjay with and without bypass |
| `results_oracle/` | 7 | Offline oracle replay (`oracle.cc`), validation against the simulator, offline size sweeps, `emit_reuse.cc`. NOTES.md is the method reference |
| `results_inst/` | 7 | In-simulator oracle by table size |
| `results_win/` | 6-8 | The 42-point runs: no prefetch, SRRIP, Mockingjay, oracle, predictor (16/64 ways) |
| `results_pred/` | 8-9 | Predictor variants, diagnosis (shadow sees reuse, not utility), dual shadow, BRRIP, size sweep, degree 4, final all-window runs (`p5/`) |
| `results_prof/` | 10 | Prophet-style policy, 16K-64K sweeps, 262,144-entry runs, reuse-oracle control |
| `results_impl/` | 9, 11 | `hk/` Hawkeye and mj_util, `flt/` Triangel filters, `glb/` global Markov, `gap/` GAP traces, `odmr/`, `pd/` density hints, `reuse/` reuse oracle; each has NOTES.md and regression evidence. `queue/` is the job runner |
| `results_mc/` | 12 | Four-core runs: `mixes.txt`, 6 mixes x 6 policies, `alone/` single-core baselines for weighted speedup, `regress/` 1-core bit-identity check |

## 7. Build and run

```bash
# Build (one at a time: the script edits inc/champsim.h and copies the chosen .llc_pref
# to prefetcher/llc_prefetcher.cc, and every build starts with `make clean`)
./build_champsim.sh bimodal no no no triangel_cfg lru 1      # -> bin/bimodal-no-no-no-triangel_cfg-lru-1core
./build_champsim.sh bimodal no no no triangel_cfg lru 4      # 4-core build

# Single-core run with the report's window (20M warmup + 100M measured, skip K in {0,3e8,6e8,9e8,1.2e9})
mkdir -p /tmp/run_sphinx3 && cd /tmp/run_sphinx3      # the prefetcher writes triangel_joint_dist.csv into the cwd
TRIANGEL_POLICY=util_sampled TRIANGEL_SETS=256 TRIANGEL_SHADOW_WAYS=16 TRIANGEL_INSERT=brrip \
  <repo>/bin/bimodal-no-no-no-triangel_cfg-lru-1core \
  -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions 0 \
  -traces <repo>/dpc3_traces/482.sphinx3-1522B.champsimtrace.xz > out.txt

# Four-core mixes (10M warmup + 50M per core, TRIANGEL_SETS=1024 = 4,096 entries per core)
results_mc/run_mix.sh <mix> <policy>; python3 results_mc/summarize.py
```

The canonical, parameterised run scripts are `results_pred/run_p5.sh` (single core) and
`results_mc/run_mix.sh` (four cores). A run is complete only if its output contains
`LLC Triangel metadata utility` and `CPU 0 cumulative IPC` with at least 100M instructions.

Rough cost on the author's M1 MacBook Air: about 0.5 finished single-core runs per minute with 7
in parallel (about 14 minutes each). A four-core mix that includes mcf takes over 25 minutes.

### Data that is not in git

| Data | Size | How to get it |
| --- | --- | --- |
| DPC-3 traces (`../dpc3_traces/`, via the `dpc3_traces` symlink) | 7.4 GB for the 15 traces present; 10 are used | `scripts/download_dpc3_traces.sh` (stock ChampSim script). Used: 403.gcc-16B, 437.leslie3d-273B, 450.soplex-92B, 462.libquantum-1343B, 482.sphinx3-1522B, 605.mcf_s-665B, 605.mcf_s-1644B, 619.lbm_s-3766B, 620.omnetpp_s-874B, 623.xalancbmk_s-700B |
| GAP traces (`gap_traces/<name>/<name>.trace.gz`: bfs-10, cc-5, pr-3) | 1.8 GB | ML-DPC trace set on Box; exact folder, file ids and sha256 in `results_impl/gap/NOTES.md` |
| LLC demand streams (`results_oracle/streams/`, `results_impl/gap/streams/`) | 1.4 GB | `results_oracle/record.sh <trace> <skip>` with the `record` binary |
| Oracle future files (`results_*/future/*.bin`) | 140 MB | `results_oracle/oracle <stream> --same-page 0 --lead 200 --pq-delay 300 --emit-future <out>` (build: `clang++ -O2 -std=c++17 -o oracle oracle.cc`). The global Markov design uses its own `results_impl/glb/oracle_glb.cc` |
| Reuse-oracle files (`results_oracle/reuse/*.bin`) | 89 MB | `results_oracle/emit_reuse` (build from `emit_reuse.cc`) |

All `*.bin` files are git-ignored. To re-run any oracle policy, regenerate the future file for
exactly that trace and skip first.

## 8. Pitfalls that have already cost time

1. **Absolute paths.** Run scripts set `B=/Users/lakshsidhu/ACA/Champsim`, and so do
   `docs/report_src/collect.py` and `figs_mc.py`. Change `B` on another machine.
2. **zsh does not word-split unquoted variables.** In zsh, `$ARGS` with spaces becomes one
   argument, so a test run printed only the banner and exited. That produced a false
   "identical" regression. Write run scripts in bash (`#!/bin/bash`) or use arrays.
3. **BSD sed.** The stock `build_champsim.sh` used `\<NUM_CPUS 1\>`, which only GNU sed
   understands. On macOS, "4-core" builds were silently single-core. This is fixed, but always
   check `Number of CPUs: 4` in multi-core output.
4. **Never build in parallel** in one checkout (see section 7). Running binaries in parallel is
   fine if each run has its own working directory (the run scripts use `.work_<trace>/`).
5. **Oracle and `prof` are single-core only.** They refuse to run when `NUM_CPUS > 1`.
6. **The offline replay (`oracle.cc`) is a rough guide, not IPC.** It overestimates SRRIP's tiny
   useful-prefetch counts by 3-5x (prefetch fills perturb the LLC), badly underestimates
   libquantum and overestimates mcf about 2x. Every IPC claim comes from in-simulator runs.
7. **Superseded numbers.** Same-page results (`results_mj_vs_srrip/`) and the early Stage 1
   correlations (0.12/0.17) are replaced by the cross-page ones (0.21/0.30). The 3-trace
   predictor result in early notes was the best case; the 42-point result is the one to quote.
8. **Byte-identical regression is the bar** for any change to a shared prefetcher. The
   multi-core patch was accepted only after 1-core output matched the old binaries exactly
   (`results_mc/regress/`, `scripts/regress_mc.sh`). Keep that discipline.

## 9. Limitations and open items

- "ICP" from the original problem statement has no citation and could not be identified;
  `markov_glb` is a stand-in.
- Only a summary of the Prophet paper was read. The `prof` policy is fragile: the mcf gain
  disappears at `TRIANGEL_PROF_ELACC >= 10%` (it depends on one PC with 8.5% accuracy). The
  leslie3d gain does not reproduce at window 300M.
- Large-table (16K-262K) runs use one window per trace. Storage figures use assumed bit widths
  (about 4 bytes per entry).
- The GAP traces' input graph is undocumented upstream.
- Not done: Triage degree-4 with Hawkeye; Mockingjay and the oracle on the filtered and global
  designs; more windows and sizes for the newer policies; oracle in multi-core.
- An October "final package" (`final/` with DECISIONS.md, a slide deck and a .docx report) no
  longer exists. The PDF in `docs/` replaces it and covers everything since.
