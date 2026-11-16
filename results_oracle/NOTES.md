# Utility oracle (Phase 2): method, validation, first results

Offline replay of the Triangel-style metadata table over a recorded LLC stream.
Window for all numbers: skip 0, 20M warmup, 100M simulated, 1 core.

## Pipeline

1. `prefetcher/record.llc_pref` (build: `./build_champsim.sh bimodal no no no record lru 1`)
   logs the no-prefetch LLC demand stream plus every LLC fill/eviction, with core cycles.
   `results_oracle/record.sh <trace> <skip>` writes `streams/<trace>.skip<k>.bin`.
2. `oracle.cc` (`clang++ -O2 -std=c++17 -o oracle oracle.cc`) replays it.
   `./oracle streams/X.bin --policy srrip|oracle --sets N --same-page 0 --lead 200 --pq-delay 300`
3. `sweep.sh` / `sweep_jobs.txt` run the table-size sweep into `sweep/`.

## Scoring model (what "useful" means offline)

A prefetch for line X issued at demand t is useful iff X is not resident at the
LLC lookup (t + pq-delay), X's next demand j was a baseline miss, the demand
arrives at least `lead` cycles after the lookup, X survives in its LRU set until j
(fewer than 16 distinct other lines touched in between), and j is unclaimed (first
issuer gets credit). Targets on a different 4 KB page from the trigger are dropped,
as `CACHE::prefetch_line` does when `--same-page 1` (the old build; the current build crosses pages). Lines fetched by earlier prefetches are tracked.

`oracle` policy = Belady MIN where only useful lookups count as reuses (evict the
entry whose next useful lookup is furthest; bypass an insertion that is no sooner).
Future useful lookups come from a pass with an unbounded table, so they are an
idealisation.

## Validation against the in-simulator SRRIP runs

| check | result |
| --- | --- |
| metadata lookups | exact (sphinx3, soplex), 16 off of 4.03M (mcf) |
| metadata hits | exact on sphinx3 (814); within 0.2% on soplex and mcf |
| prefetches issued (same-page on, old build) | 152/152, 22,876/22,862, 38,080/37,767 |
| residency reconstruction vs recorded hit flag | 100% agreement over 9M accesses |
| per-prefetch residency, soplex, matched by demand index | 99.7% agree (27,425 of 27,507) |
| SRRIP useful prefetches (in-sim / replay, old build) | 0/0, 19/46, 531/2,088 |

The replay overestimates SRRIP's tiny absolute useful counts by about 4x. Cause:
prefetch fills perturb LRU victims, so the simulator's LLC contents drift from the
no-prefetch run, flipping residency for about 0.3% of prefetches, which is the
same size as the real signal (about 0.2% of issued prefetches actually fetch).
Treat SRRIP replay numbers as an upper bound; the oracle's numbers are far above
this noise floor.

## Findings that affect earlier stages

- `CACHE::prefetch_line` (src/cache.cc:1389) drops any prefetch whose target is on a
  different 4 KB page from the trigger. That is now fixed for the Triangel-style LLC
  prefetchers via `prefetch_line_xpage` (other prefetchers are unchanged). **It did not
  change the conclusion**: the dropped prefetches were also almost all aimed at lines
  already in the LLC. Re-run of the ten-trace SRRIP vs Mockingjay comparison with
  cross-page prefetching (results_xpage/, `python3 -I results_xpage/summarize.py`):

  | pooled, 10 traces | SRRIP | Mockingjay |
  | --- | --- | --- |
  | useful / metadata hit, same-page (old) | 0.23% | 17.4% |
  | useful / metadata hit, cross-page (new) | 0.66% | 21.6% |
  | prefetches that actually fetch (LLC miss) | 2,991 of 310,819 | 102,440 of 440,564 |

  IPC is unchanged to within noise (Mockingjay vs SRRIP: sphinx3 +2.22%, soplex +0.67%,
  libquantum +0.12%, omnetpp +0.12%, mcf-1644B -0.10%, others within 0.07%).
- The real limiter is that 99%+ of SRRIP's issued prefetches hit a line already
  resident in the LLC, so almost none fetch anything.

## Results (replay, cross-page, lead 200, pq-delay 300)

Useful prefetches / coverage of baseline LLC misses, by table entries (SRRIP | oracle):

| entries | soplex | sphinx3 | mcf-1644B |
| --- | --- | --- | --- |
| 256 | 0 \| 11,682 / 0.63% | 0 \| 5,398 / 0.49% | 0 \| 45,019 / 1.49% |
| 512 | 0 \| 21,392 / 1.16% | 0 \| 10,782 / 0.98% | 0 \| 74,034 / 2.45% |
| 4,096 | 186 / 0.01% \| 112,544 / 6.10% | 0 \| 87,882 / 7.99% | 7,602 / 0.25% \| 171,016 / 5.66% |
| 8,192 | 2,109 / 0.11% \| 187,161 / 10.15% | 6 \| 176,279 / 16.0% | 64,812 / 2.15% \| 173,815 / 5.76% |

The oracle at 512 entries beats SRRIP at 8,192 on all three traces (16x smaller); at
256 entries (32x smaller) it does so on soplex and sphinx3 but not mcf. The same-page
sweep is kept in sweep_samepage/.

The replay overestimates SRRIP's absolute useful counts by 3-5x against the simulator
(cross-page: soplex 186 vs 72, mcf-1644B 7,602 vs 1,639, sphinx3 0 vs 0).

## Oracle inside ChampSim (IPC): results_inst/

`prefetcher/triangel_cfg.llc_pref` (build `./build_champsim.sh bimodal no no no triangel_cfg lru 1`)
runs SRRIP or the oracle, chosen by `TRIANGEL_POLICY`, with `TRIANGEL_SETS` sets x 16 ways and
`ORACLE_FUTURE=results_oracle/future/<trace>.skip0.bin` (made with `oracle --emit-future`).
The table trains from the real miss stream; only allocation/eviction use the oracle's future
(Belady over useful lookups; a trigger's k-th demand is matched to its k-th in the recording).
Runner: `results_inst/run_cfg.sh`; tables: `python3 -I results_inst/summarize.py`.

Checks: SRRIP at 4,096 entries reproduces the earlier cross-page run exactly (sphinx3: 814 hits,
identical cycles). The offline replay predicted the in-sim oracle well (sphinx3, 4,096 entries:
87,882 replay vs 86,812 in-sim useful prefetches).

IPC gain of the oracle over SRRIP at the same table size (SRRIP IPC is flat below 8,192 entries
and equal to no prefetching):

| entries | soplex | sphinx3 | mcf-1644B |
| --- | --- | --- | --- |
| 256 | +0.18% | +0.27% | +0.44% |
| 1,024 | +0.59% | +1.13% | +1.07% |
| 4,096 | +1.75% | +3.46% | +2.16% |
| 8,192 | +2.69% | +8.07% | +1.79% |

For reference, in-sim Mockingjay at 4,096 entries gains +0.67% (soplex), +2.22% (sphinx3) and
-0.10% (mcf-1644B) over SRRIP, so it recovers roughly 38%, 64% and 0% of the oracle's gain.

Storage at equal IPC: an oracle table of 256 entries matches SRRIP at 4,096 on all three traces,
but this is nearly vacuous because SRRIP does nothing below 8,192 entries. The only trace where
SRRIP gains at all is mcf at 8,192 entries (+1.4% IPC); the oracle needs 2,048 entries (4x
smaller) to match it. sphinx3 and soplex have no SRRIP gain to match.

## All traces, five windows: results_win/

42 (trace, window) points at 4,096 entries: ten traces, windows skip 0/300M/600M/900M/1200M for
eight of them (gcc and xalancbmk at skip 0 only). Per point: a no-prefetch run (the recorder
build), SRRIP, Mockingjay and the in-sim oracle, 20M warmup + 100M simulated, cross-page.
Driver `results_win/unit.sh`, jobs `results_win/jobs.txt`, table `python3 -I results_win/summarize.py`.
The streams were deleted after use (disk); the future files are kept in `results_win/future/`.

| trace | windows | Mockingjay vs SRRIP (avg) | oracle vs SRRIP (avg, min..max) |
| --- | --- | --- | --- |
| sphinx3 | 5 | +1.99% | +3.80% (+3.26..+4.50) |
| soplex | 5 | +0.64% | +2.12% (+1.71..+2.68) |
| leslie3d | 5 | 0.00% | +1.56% (+1.19..+1.79) |
| omnetpp | 5 | +0.12% | +1.35% (+1.24..+1.53) |
| mcf-1644B | 5 | +0.16% | +1.26% (+0.63..+2.16) |
| mcf-665B | 5 | +0.03% | +1.12% (+0.93..+1.29) |
| xalancbmk | 1 | +0.06% | +0.28% |
| libquantum | 5 | +0.11% | +0.15% (+0.12..+0.17) |
| gcc, lbm | 1, 5 | 0.00% | 0.00% (no metadata hits to exploit) |

Geomean over all 42 points: Mockingjay +0.36%, oracle +1.35% over SRRIP (36 points where the oracle
makes more than 1,000 useful prefetches: +0.42% and +1.58%). The oracle is at or above Mockingjay at
every point; Mockingjay recovers about 27% of the oracle's gain overall (52% on sphinx3, 30% on
soplex, under 15% on the mcf traces and omnetpp). SRRIP vs no prefetching: +0.009% geomean, so the
Triangel-style table with SRRIP does nothing at 4,096 entries in this model.

leslie3d: SRRIP and Mockingjay get 0 metadata hits, the oracle gets 12,288 (3 x 4,096) and +1.2% to
+1.8% IPC. This fits a repeating access pattern larger than the table, where recency-based policies
thrash and a Belady-style policy keeps a fixed subset; not verified further.

Replay vs in-sim oracle useful prefetches: within about 0.8-1.25x on sphinx3, soplex, omnetpp,
leslie3d, xalancbmk; about 2x too high on mcf at windows 600M and later and on mcf-665B; far too
low on libquantum (5-841 replay vs 5,500-7,600 in-sim). Cause on libquantum not found. The offline
replay should be treated as a rough guide only; the IPC numbers come from the simulator.

## Mockingjay with and without bypass, by table size: results_mj/

`triangel_cfg` now also runs `TRIANGEL_POLICY=mj` and `mj_nobypass` (Mockingjay ported from
`triangel.llc_pref`, sampled sets scale with the table). `mj` at 4,096 entries reproduces the
earlier Mockingjay runs exactly (identical hits, bypasses and IPC). Runner `results_mj/run.sh`,
tables `python3 -I results_mj/summarize.py`.

**Bypass does not matter.** Across all 42 trace-window points at 4,096 entries the geomean gain over
SRRIP is +0.363% with bypass and +0.362% without; the oracle is +1.354%. On soplex Mockingjay
bypasses 30K-157K insertions per window and still gains the same with bypass removed. So
Mockingjay's gain comes from its eviction, not from admission control, which resolves the
confound the revised PS flagged.

IPC gain over SRRIP by table size (skip 0), SRRIP IPC flat except mcf at 8,192:

| entries | sphinx3 MJ / MJ-nobypass / oracle | soplex | mcf-1644B |
| --- | --- | --- | --- |
| 1,024 | +0.58 / +0.67 / +1.13% | +0.13 / +0.14 / +0.59% | +0.12 / +0.12 / +1.07% |
| 2,048 | +1.28 / +1.22 / +1.97% | +0.53 / +0.55 / +1.07% | -0.01 / -0.01 / +1.56% |
| 4,096 | +2.22 / +2.21 / +3.46% | +0.67 / +0.67 / +1.75% | -0.10 / -0.10 / +2.16% |
| 8,192 | +5.19 / +5.06 / +8.07% | +0.87 / +0.85 / +2.69% | +1.04 / +1.31 / +1.79% |

**Storage at equal IPC against Mockingjay (the meaningful comparison).** The oracle roughly halves
the table: soplex oracle at 2,048 entries (IPC 0.3501) beats Mockingjay at 4,096 (0.3487); mcf oracle
at 4,096 (0.1506) matches Mockingjay at 8,192 (0.1507); sphinx3 oracle at 2,048 (0.6888) is just
below Mockingjay at 4,096 (0.6904). Mockingjay gains nothing on mcf below 8,192 entries.

## Gate B (agreed by the team, 2026-10-23): passed

Measured against Mockingjay, not SRRIP, because SRRIP is flat below 8,192 entries. Pass if either:
- the oracle matches Mockingjay's IPC with a table at least 2x smaller on at least 2 of the 3 swept
  traces; or
- the oracle beats Mockingjay by at least 1 percentage point at 4,096 entries on at least 3 traces.

Result: storage test met on soplex and mcf (sphinx3 just short: 0.6888 at 2,048 vs Mockingjay 0.6904
at 4,096), so 2 of 3. IPC test met on all three: oracle minus Mockingjay at 4,096 is +1.24 points
(sphinx3), +1.08 (soplex), +2.26 (mcf-1644B). Both tests pass. Caveat: three traces at skip 0 only;
over all 42 points the oracle's lead over Mockingjay is about 1 point on the geomean.

## Not done

- Why the replay badly underestimates libquantum.
- GAP traces (no GAP trace files in dpc3_traces). The size sweeps cover only sphinx3, soplex and
  mcf-1644B at skip 0.
- Phase 3 (profile-free predictor); Gate B is passed, so this is next.
- `triangel.l1d_pref` still uses the same-page `prefetch_line`.

## Reuse-oracle control (2026-10-31)

`emit_reuse.cc` (`clang++ -O2 -std=c++17 -o emit_reuse emit_reuse.cc`) writes, per line, the global demand indices of every demand access in a recorded
stream (`reuse/<trace>.skip0.reuse.bin`; sphinx3, soplex and mcf-1644B at window 0, from `streams/`). `prefetcher/triangel_cfg.llc_pref` policy `oracle_reuse`
(env `ORACLE_REUSE`) is Belady's MIN over all lookups with bypass: the same foresight as `oracle` with a reuse objective. Runner
`results_prof/run_reuse.sh`; results `results_prof/sweep_oracle_reuse_s*`; discussion in `results_prof/NOTES.md` and the final report.
