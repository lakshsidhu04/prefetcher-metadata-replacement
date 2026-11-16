# Phase 5 (2026-10-31): Prophet-style policy, table-size regime, reuse-oracle control

Everything here was produced with the rebuilt `prefetcher/triangel_cfg.llc_pref` (policies added: `prof`, `oracle_reuse`;
profiling via `TRIANGEL_PROFILE_OUT`). The old binary and source are `bin/*.pre_prof` and `prefetcher/*.pre_prof`. The rebuilt
binary reproduces the earlier IPC and cycle counts exactly for SRRIP, Mockingjay, the predictor and the oracle (sphinx3, window 0).
All numbers in the final report are recomputed from these outputs by `final/make_final.py`; this file only says what is here.

## Layout

| Directory | What it holds |
| --- | --- |
| `profile/skip<K>/` | Profiling runs: SRRIP with 16,384 sets x 16 ways (262,144 entries, 1 MB at an assumed 4 bytes per entry), degree 1. `<trace>.txt` is the run (its IPC is the large-table reference), `<trace>.profile` is per training PC: inserted, issued, redundant, useful, wasted (whole run, warmup included). 10 windows-0 profiles plus four at 300M |
| `self/`, `cross/` | `prof` policy at 4,096 entries with the profile of the same window (`self`) or of window 0 (`cross`) |
| `elacc_<x>/` | `prof` with EL_ACC = x (the insertion-hint accuracy threshold; default 0.01) |
| `sweep_<policy>_s<sets>/` | Table sizes above the earlier sweep: 1,024 sets = 16K entries, 2,048 = 32K, 4,096 = 64K; policies srrip, mj, util (BRRIP, 16 shadow ways), oracle, prof, oracle_reuse |
| `jobs_final.txt`, `jobs_extra.txt`, `jobs_32k.txt`, `jobs_reuse.txt` | The queues that ran (`gen_jobs_final.py` makes the first three; `run.sh` and `run_reuse.sh` execute them) |
| `jobs.txt`, `jobs2.txt`, `gen_jobs.py` | A larger plan (206 jobs) that was cut after its first 14 jobs: the machine sustained about 0.5 jobs per minute with 7 in parallel, so it would have taken 6 to 8 hours |

## What the `prof` policy is

Prophet (Li et al., ISCA 2025) hints: per-PC accuracy = useful / issued prefetches, profiled with insertion filtering off, a 1 MB table and degree 1;
a one-bit insertion hint (accuracy >= EL_ACC) and a two-bit replacement level (four bins of width 1/4 starting at EL_ACC); the victim is the lowest-level
entry, LRU among them. Assumptions here: EL_ACC = 1% (the paper gives no value), per exact PC, redundant prefetches count as issued, a PC missing from
the profile inserts at level 0, and the profile comes from the same window (flatters it). Not modelled: resizing, hint delivery, victim buffer, merging
across inputs. It is a Prophet-*style* baseline.

## What `oracle_reuse` is

Belady's MIN over all lookups of a trigger (evict the entry whose next lookup is furthest; bypass an insertion whose own next lookup is no sooner),
from `results_oracle/emit_reuse.cc` run on the original recorded streams (sphinx3, soplex, mcf-1644B, window 0). Same foresight as `oracle`, reuse
instead of utility objective: `oracle` over `oracle_reuse` isolates the utility objective. mcf-1644B was also run at 16K and 64K entries
(`sweep_oracle_reuse_s1024`, `_s4096`) but no other policy was run there, so those two runs are not used in the report.

## Results in one place (window 0 unless stated; numbers are in `final/tables/`)

- 262,144-entry SRRIP over no prefetching: sphinx3 +61.4%, soplex +34.0%, leslie3d +10.9%, omnetpp +6.2%, mcf-1644B +3.3%, mcf-665B +0.1%, others 0.
  Entries allocated in that run: sphinx3 63K, soplex 322K, leslie3d 451K, omnetpp 528K, mcf-1644B 3.0M.
- SRRIP has a cliff at the working set (sphinx3: +0.3% at 16K, +15.0% at 32K, +57.9% at 64K entries); Mockingjay / predictor / oracle are at
  +12.7 / +10.5 / +17.2% at 16K and +31.9 / +25.1 / +34.4% at 32K.
- Control: the utility objective adds +1.0 / +1.1 / +3.5% over the reuse oracle on soplex at 4K / 16K / 64K and +2.7% on sphinx3 at 16K; nothing on sphinx3
  at 4K and 64K or mcf-1644B at 4K.
- Prophet-style at 4,096 entries: sphinx3 0.0%, soplex +0.1%, leslie3d +0.5%, mcf-1644B +1.8% (84% of the oracle's gain), omnetpp 0.0%; leslie3d +4.8% at 64K
  entries (oracle +5.3%). Why: the profile's accuracy hint is an admission filter. sphinx3: 93% of entries come from top-accuracy PCs, so nothing is filtered
  and it degenerates to LRU; mcf-1644B and leslie3d: PCs holding 99.3% and 82.7% of the entries are discarded.

## Caveats

One window per trace for everything above 8K entries and for `prof`, except the staleness check (window 300M). omnetpp and mcf-1644B were not swept above
8K entries. The 4,096-entry all-window evidence is in `results_win/` and `results_pred/p5/`. The oracle's `ORPHANED_HITS` are 11.6% of its useful prefetches
(credit lost when the issuing entry is evicted before the demand); IPC is unaffected.
