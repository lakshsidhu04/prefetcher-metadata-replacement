# Phase 3: profile-free utility predictor (2026-10-23)

Code: `utility predictor` policies in `prefetcher/triangel_cfg.llc_pref` (header comment explains each).
Runner `results_pred/run.sh`, table `python3 -I results_pred/summarize.py`. 4,096 entries, skip 0,
20M warmup + 100M simulated. Also changed `src/cache.cc`: LLC-origin prefetches that carry metadata
now report their LLC hit to the prefetcher (so redundant prefetches can be counted); only matters for
binaries rebuilt after this change. Rebuilt SRRIP reproduces the saved SRRIP IPC exactly.

## Results (IPC gain over SRRIP; share of the oracle's gain in brackets)

| policy | sphinx3 | soplex | mcf-1644B |
| --- | --- | --- | --- |
| Mockingjay | +2.22% (64%) | +0.67% (38%) | -0.10% (0%) |
| util (trains on its own prefetch outcomes) | +0.00% (0%) | +1.01% (58%) | -0.22% (-10%) |
| util_sampled (trains on a shadow of sampled sets) | +3.14% (91%) | +0.86% (49%) | +0.95% (44%) |
| util_sampled_nobypass | +2.89% (84%) | +0.85% (49%) | +0.82% (38%) |
| util_oracle (imitates oracle labels) | +0.48% (14%) | +0.24% (14%) | +1.87% (86%) |
| oracle | +3.46% | +1.75% | +2.16% |

Mockingjay mcf figure is from results_mj at 4,096 entries (no skip0 sets256 file for mcf in the
table the script reads, so the script prints "missing" there).

## Reading

- `util` (learn only from outcomes of the entries it keeps) fails on sphinx3 and mcf: under SRRIP the
  table almost never hits there, so it gets almost no feedback and bypasses nearly everything.
- `util_sampled` fixes that by learning from every training event in a shadow of 1/8 of the sets (64
  ways each): a trigger->target pair counts as useful if it repeats before the shadow evicts it. It
  beats Mockingjay on all three traces here, and bypass adds only 0.2-0.3 points.
- `util_oracle` is NOT a clean upper bound: it did better in an earlier iteration (+2.83/+0.95/+1.82%,
  LRU tie-break, outcome training mixed in) than after the tie-break became SRRIP. Not investigated.

## Caveats

- Three traces, one window, 4,096 entries only. No GAP traces. Nothing here is a Gate C verdict yet.
- The shadow holds 32 sets x 64 ways = 2,048 entries of trigger/target/signature, about half the real
  4,096-entry table. The PS asks for predictor storage to be counted in the storage-at-equal-IPC
  result, so this has to be shrunk or accounted for.
- Most prefetches issued on mcf (90%) are redundant (line already in the LLC).

## Sweeps (3 traces, skip 0; `python3 -I results_pred/summarize_sweep.py`, runner `run_sweep.sh`)

`TRIANGEL_SHADOW_WAYS` sets the shadow size. Shadow storage as a share of the table is ways / 128
(16 ways = 12.5%, 64 ways = 50%).

IPC gain over SRRIP at 4,096 entries by shadow size:

| trace | 8 ways | 16 | 32 | 64 | Mockingjay | oracle |
| --- | --- | --- | --- | --- | --- | --- |
| sphinx3 | +2.85% | +2.94% | +3.01% | +3.14% | +2.22% | +3.46% |
| soplex | +0.87% | +0.90% | +0.91% | +0.86% | +0.67% | +1.75% |
| mcf-1644B | -0.17% | -0.17% | -0.17% | +0.95% | -0.10% | +2.16% |

16 shadow ways keep nearly all of the gain on sphinx3 and soplex. mcf needs the 64-way shadow: its
correlations repeat at long distances, so a small shadow never sees a repeat.

IPC gain over SRRIP by table size, 16 shadow ways (util_sampled / Mockingjay / oracle):

| entries | sphinx3 | soplex | mcf-1644B |
| --- | --- | --- | --- |
| 1,024 | +0.38 / +0.58 / +1.13% | +0.15 / +0.13 / +0.59% | +0.01 / +0.12 / +1.07% |
| 2,048 | +1.12 / +1.28 / +1.97% | +0.47 / +0.53 / +1.07% | +0.00 / -0.01 / +1.56% |
| 4,096 | +2.94 / +2.22 / +3.46% | +0.90 / +0.67 / +1.75% | -0.17 / n/a / +2.16% |
| 8,192 | +6.09 / +5.19 / +8.07% | +1.28 / +0.87 / +2.69% | -1.02 / +1.04 / +1.79% |

Against Mockingjay the predictor wins at 4,096 and 8,192 entries on sphinx3 and soplex and is slightly
behind at 1,024-2,048. On soplex its 4,096-entry IPC (0.3495) matches Mockingjay's 8,192-entry IPC
(about 0.3494, derived from its +0.87% over SRRIP); on sphinx3 it falls between Mockingjay at 4,096 and 8,192, so the saving there is
well under 2x. mcf-1644B: no gain with 16 ways, and -1.02% at 8,192 (Mockingjay +1.04%).

## All traces, five windows (`python3 -I results_win/summarize_pred.py`, runner `results_win/run_pred.sh`)

42 trace-window points at 4,096 entries, 16 shadow ways (12.5% of the table); the mcf windows (10
points) also at 64 ways. Geomean IPC gain over SRRIP:

| | Mockingjay | util_sampled (16 ways) | oracle |
| --- | --- | --- | --- |
| all 42 points | +0.363% | +0.380% | +1.354% |
| 36 points where the oracle gains >0.1% | +0.424% | +0.444% | +1.581% |
| mcf windows (10) | +0.095% | +0.042% (64 ways: +0.313%) | +1.189% |

Per-trace averages (Mockingjay / util_sampled 16 / oracle): sphinx3 +1.99 / +2.36 / +3.80%; soplex
+0.64 / +0.68 / +2.12%; mcf-665B +0.03 / +0.14 / +1.12%; xalancbmk +0.06 / +0.07 / +0.28%;
mcf-1644B +0.16 / -0.06 / +1.26% (64 ways +0.49%); omnetpp +0.12 / +0.08 / +1.35%; libquantum
+0.11 / 0.00 / +0.15%; leslie3d 0 / 0 / +1.56%; gcc and lbm 0 everywhere.

**Reading.** Over all windows the predictor ties Mockingjay (+0.380% vs +0.363%, about 28% of the
oracle's gain against 27%) while costing a 12.5% shadow. It beats Mockingjay on sphinx3 and mcf-665B,
is level on soplex and xalancbmk, and loses on mcf-1644B, omnetpp and libquantum. The first three-trace
result (91/49/44% of the oracle gain) was the best case. leslie3d is untouched: SRRIP and Mockingjay
get no metadata hits there and neither does this predictor, while the oracle gets +1.56%. A 64-way
shadow helps mcf-1644B but costs 50% of the table.

## Diagnosis and variants (2026-10-24; skip 0, 4,096 entries, five traces)

Scripts: `results_pred/summarize_diag.py` (runner `run_diag.sh`, `TRIANGEL_DIAG=1` compares the shadow's
labels with the oracle's, decisions unchanged), `summarize_exp.py` (runner `run_exp.sh`). New flags in
`triangel_cfg`: `TRIANGEL_SHADOW_STRIDE`, `TRIANGEL_INSERT=brrip`, `TRIANGEL_LONG_WAYS/STRIDE`, policy
`util_dual`. The single-shadow code was refactored for `util_dual`; sphinx3 brrip_w16 reproduces
exactly (IPC 0.696079).

**Diagnosis.**
- The shadow almost never labels a pair useful: under 1% at 16 and 64 ways on every trace tested
  (3-6% at 256 ways), while the oracle labels 17-58% useful. A 16-way shadow is the same capacity as
  the table's own sets, so it asks "would an LRU table of this size have hit", which is reuse.
  Longer shadows see more repeats (mcf: +1.85% at 256 ways, 86% of the oracle gain) but cost 200% of
  the table.
- A long shadow can saturate: sphinx3 at 256 ways labels 99.8% of pairs useful, every PC scores the
  same and IPC falls to SRRIP's (+0.00%). Different traces want different reach.
- leslie3d and omnetpp do not respond to any variant (+0.00-0.11%). My hypothesis that leslie3d was
  cyclic-pattern thrashing was not supported: BRRIP-style insertion gave +0.06-0.09%, not the oracle's
  +1.52%. The reason is still unknown.

**IPC gain over SRRIP (shadow cost = shadow entries / 4,096 table entries):**

| config | cost | leslie3d | omnetpp | mcf-1644B | sphinx3 | soplex |
| --- | --- | --- | --- | --- | --- | --- |
| Mockingjay | - | +0.00% | +0.12% | -0.10% | +2.22% | +0.67% |
| 16 ways | 12% | +0.00% | +0.09% | -0.17% | +2.94% | +0.90% |
| 64 ways | 50% | +0.00% | +0.08% | +0.95% | +3.14% | +0.86% |
| 256 ways | 200% | +0.00% | +0.11% | +1.85% | +0.00% | +1.05% |
| BRRIP insert, 16 ways | 12% | +0.06% | +0.09% | -0.18% | +3.06% | +0.92% |
| BRRIP insert, 64 ways | 50% | +0.09% | +0.09% | +1.30% | +3.18% | +0.92% |
| 256 ways, 1/32 of sets | 50% | +0.00% | +0.09% | +1.77% | +0.00% | +1.01% |
| 256 ways, 1/64 of sets | 25% | +0.00% | +0.09% | +1.77% | +0.00% | +1.10% |
| dual (16 ways + 256 ways at 1/64, BRRIP) | 38% | +0.08% | +0.09% | +1.44% | +2.51% | +0.96% |
| oracle | - | +1.52% | +1.26% | +2.16% | +3.46% | +1.75% |

BRRIP-style insertion helps a little everywhere and costs nothing, so it is worth keeping. `util_dual`
(product of a short and a long shadow's scores) beats Mockingjay on four of the five traces but
needs a 38% shadow, and gives back 0.5 points on sphinx3 against the short shadow alone. Only the
five traces above were run, one window each; the all-window comparison is still the 16-way one above.

## Phase 4: size sweep and a Triage-style prefetcher (2026-10-24)

`python3 -I results_pred/summarize_p4.py`, runner `run_p4.sh`, jobs `p4_jobs.txt`. skip 0, 20M warmup + 100M.
util_sampled here is the BRRIP-insertion, 16-shadow-way version (12.5% shadow). New flag in `triangel_cfg`:
`TRIANGEL_DEGREE`. Degree-1 SRRIP sphinx3 reproduces the saved IPC exactly after the change.

**Table-size sweep, 256 to 8,192 entries (1/16x to 2x of 4,096).** IPC gain over SRRIP at the same size
(Mockingjay / util_sampled / oracle):

| entries | sphinx3 | soplex | mcf-1644B |
| --- | --- | --- | --- |
| 256 | +0.13 / +0.10 / +0.27% | +0.03 / +0.02 / +0.18% | +0.04 / -0.01 / +0.44% |
| 1,024 | +0.58 / +0.38 / +1.13% | +0.13 / +0.16 / +0.59% | +0.12 / +0.01 / +1.07% |
| 4,096 | +2.22 / +3.06 / +3.46% | +0.67 / +0.92 / +1.75% | -0.10 / -0.18 / +2.16% |
| 8,192 | +5.19 / +6.34 / +8.07% | +0.87 / +1.56 / +2.69% | +1.04 / -1.23 / +1.79% |

Table needed to match Mockingjay's IPC at 4,096 entries (interpolated, shadow not counted):
sphinx3 util_sampled 3,036 entries (0.74x), oracle 2,298 (0.56x); soplex util_sampled 2,715 (0.66x),
oracle 1,155 (0.28x). For mcf-1644B the reference is meaningless: Mockingjay at 4,096 is below SRRIP,
so "oracle 256 entries" is vacuous; mcf util_sampled does not reach it below 7,023 entries. SRRIP is
flat across sizes except mcf at 8,192. Adding the 12.5% shadow, util_sampled's net saving is roughly
0.74x -> 0.86x (sphinx3) and 0.66x -> 0.78x (soplex). Only these three traces were swept.

**Triage-style prefetcher (degree 4).** `TRIANGEL_DEGREE=4` chains lookups: after prefetching a
trigger's target, that target is looked up and its target prefetched, up to four. This is our own
approximation of Triage's multi-degree behaviour, not Triage (no Hawkeye, no dynamic resizing, no
training on prefetch hits). The oracle's recorded future assumes degree 1, so it is not run here.
IPC gain over SRRIP at degree 4, 4,096 entries:

| trace | degree 4 vs degree 1 (SRRIP) | Mockingjay | util_sampled |
| --- | --- | --- | --- |
| sphinx3 | +0.00% | +1.97% | +3.22% |
| soplex | +0.00% | +0.32% | +0.97% |
| mcf-1644B | +0.28% | -0.34% | -0.44% |
| omnetpp | +0.00% | +0.05% | +0.08% |
| leslie3d | +0.00% | +0.00% | +0.06% |
| mcf-665B | -0.01% | +0.02% | +0.20% |

SRRIP barely gains from chaining (its table rarely hits). util_sampled is at least level with
Mockingjay on five of six traces and wins sphinx3, soplex and mcf-665B; both lose on mcf-1644B.
The ordering is the same as at degree 1, so the result is not specific to one prefetch degree, but it
is the same predictor on the same code, so it is weaker evidence than a separately built prefetcher.

**Not done / cannot do.** No GAP traces. "ICP" in the original PS has no citation and I could not find
a prefetcher of that name (web search, 2026-10-24); the nearest real Triangel successor found is
Streamline (HPCA 2026), which I have not read or implemented. Triage has no public ChampSim source that
I could find. Single window per trace for everything in this section.
