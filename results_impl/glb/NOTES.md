# markov_glb: global-history, two-successor Markov temporal prefetcher (feature tag `glb`)

Date: 2026-11-13 (implemented 10:58-11:10 IST). Group G4.

## Why
The problem statement asks for a third temporal prefetcher ("a low-storage successor such as ICP"). ICP
could not be identified, so the project substitutes a structurally different temporal prefetcher: a
global-history, multi-successor Markov (address-correlation) prefetcher in the style of the Markov
prefetcher (Joseph and Grunwald, ISCA 1997) and of STMS/Domino-style global temporal streams, held on chip
in the same set-associative metadata table as the Triangel-style prefetcher. This lets the same metadata
replacement policies (SRRIP, Mockingjay, the utility predictor, the oracle) be compared on a second
prefetcher whose correlations are much noisier (global, interleaved across PCs).

## Files
- `prefetcher/markov_glb.llc_pref` (new; copy of `triangel_cfg.llc_pref` plus the options below)
- `bin/bimodal-no-no-no-markov_glb-lru-1core` (built in a private copy of the tree, then installed)
- `results_impl/glb/oracle_glb.cc`, `oracle_glb` (copy of `results_oracle/oracle.cc` plus the same two
  options; `clang++ -O2 -std=c++17 -o oracle_glb oracle_glb.cc`)
- `results_impl/glb/future/<trace>.skip0.bin`: oracle futures for global training, two targets
- `results_impl/glb/replay/<trace>.{oracle,srrip}.txt`: offline replays (global, two targets)
- `results_impl/glb/regression/`: regression and smoke-test outputs, source diffs

## New options (defaults reproduce triangel_cfg exactly)
- `TRIANGEL_TRAIN=pc` (default) | `global`. With `global` one register holds the previous LLC demand miss
  line A and the PC that missed on it. On each LLC demand miss B with B != A, the pair A -> B is trained
  with that stored PC as the entry's training PC (the signature util_sampled, util* and Mockingjay use on
  insertion), then the register becomes (B, current PC). The util_sampled shadow sees exactly the same
  training events (same trigger, target and PC). The per-PC training table is unused. Any other value
  is rejected.
- `TRIANGEL_TARGETS=1` (default) | `2`. With 2 each metadata entry holds two successors in MRU order.
  Training A -> B: B == successor 0: no change; B == successor 1: swap; otherwise successor 1 :=
  successor 0, successor 0 := B. A newly allocated entry starts with successor 0 = B, successor 1 empty.
  A lookup hit prefetches successor 0 (as before), then successor 1 if it is valid, differs from the
  trigger and from successor 0. Both prefetches carry the entry's metadata word, so each is credited to
  the entry (utility_count, useful/redundant/wasted accounting, util outcome training). The shadow
  entries also keep two successors with the same MRU update; a shadow entry is confirmed (useful) if B
  matches either stored successor. `TRIANGEL_TARGETS=2` with `TRIANGEL_DEGREE>1` is rejected (exit 1).
- Extra statistic, printed only when TARGETS=2 (so default output is unchanged):
  `HITS_WITH_TWO_TARGETS` (ROI lookup hits on an entry with a valid distinct second successor) and
  `SECOND_TARGET_PREFETCHES` (of those, issued; already included in PREFETCHES_ISSUED).
- Header line gains ` [global miss-history training]` and/or ` [2 targets per entry]` only when the
  options are on.
- All policies keep working: srrip, mj, mj_nobypass, util_sampled (smoke-tested), and oracle with a
  global future (smoke-tested); the other util*/prof/oracle_reuse paths are untouched code but were not
  tested with the new options (prof profiles and reuse futures assume per-PC training anyway).

## Assumptions
1. Training only on LLC demand misses (as triangel_cfg); hits do not update the global register.
2. "B != A" compares line addresses. When B == A nothing is trained, but the register is still
   overwritten with (B, current PC), as the per-PC table is in triangel_cfg; so a repeated miss to the
   same line by a different PC changes the PC that will train the next pair.
3. The entry's training PC (signature) under global training is the PC that missed on the trigger A,
   not the PC that missed on B. This is the natural analogue of per-PC training, where both are equal.
4. On a training hit to an existing entry, the entry's signature/PC is not changed (as in triangel_cfg).
5. The lookup still happens on every LLC demand access (hits and misses); the Mockingjay hit update on a
   lookup uses the current access's PC (unchanged code).
6. A lookup issues both prefetches in order successor 0, successor 1 at degree 1; there is no confidence
   counter per successor (the published Markov prefetcher keeps up to four successors with priority by
   recency; here two, MRU order).
7. Oracle: a lookup is "useful" if any prefetch it issues is useful; the Belady objective is unchanged.
   The futures are computed by the same idealised unbounded-table first pass, now with global training
   and two MRU successors.
8. Storage: an entry now carries two targets (trigger + 2 targets instead of trigger + 1), so at 4,096
   entries the TARGETS=2 table is roughly 1.5x the storage of the single-target table (more if targets
   are stored uncompressed). The comparison is at equal entry count, not equal storage.

## Differences from the published designs
- Joseph and Grunwald's Markov prefetcher uses an off-chip-sized (1-2 MB) table with up to 4 successors
  and prefetches all of them into a prefetch buffer at the L1/L2 boundary; here 4,096 entries x 2
  successors in the LLC, prefetching into the LLC, with cross-page prefetches.
- STMS/Domino keep a global miss history buffer in DRAM and replay streams (degree > 1, lookahead);
  here there is no history buffer and no stream replay: one successor pair per trigger, degree 1.
- No confidence/hysteresis per successor; replacement of the table is the selectable policy.

## Regression evidence (all on 482.sphinx3-1522B, 1M warmup + 4M simulated, TRIANGEL_SETS=256)
Installed binary (final build) vs `bin/bimodal-no-no-no-triangel_cfg-lru-1core`, diff after removing
"Simulation time" lines: IDENTICAL for `srrip`, `mj`, and `util_sampled TRIANGEL_SHADOW_WAYS=16
TRIANGEL_INSERT=brrip` (regression/old_*.txt vs regression/r_*.txt). The first build (before the
TARGETS=2 statistics were added) was also identical for these three and for an explicit
`TRIANGEL_TRAIN=pc TRIANGEL_TARGETS=1` srrip run (regression/explicit_srrip.txt).

oracle_glb without the new options: emitted future for sphinx3 is byte-identical (cmp) to
`results_win/future/482.sphinx3-1522B.skip0.bin`, and its srrip and oracle replays are identical to
`results_win/replay/skip0/482.sphinx3-1522B.{srrip,oracle}.txt`. The newly recorded leslie3d and omnetpp
streams also produce PC-mode futures byte-identical to `results_win/future/<trace>.skip0.bin`, so they are
the same window as all earlier results.

Smoke tests (regression/, short runs):
- sphinx3 global+2, srrip: 2 hits, 2 issued (the short window has few repeats under global training);
  util_sampled: 255 hits, 255 issued, 12 useful, 17,500 bypasses (vs per-PC: 249 hits, 92 useful).
  TARGETS=2 alone with per-PC training changed nothing on this window (no entry got a second successor
  in the first build, which had no counter; see mcf below).
- mcf_s-1644B global+2, srrip: 3,718 hits, 3,931 issued = 3,718 + 213 second-successor prefetches, 4
  useful; util_sampled: 751 hits, 760 issued (9 second), 2 useful, 17,145 bypasses. Per-PC + 2 targets
  srrip: 3,700 hits, 3,937 issued (237 second), 70 useful. Accounting checks: issued = hits (with a
  first successor) + SECOND_TARGET_PREFETCHES.
- sphinx3 global+2 oracle with the global future: 1,082 hits, 1,121 issued, 306 useful, 39,390 bypasses.

Offline replays (full window, global + 2 targets), useful prefetches srrip -> oracle:
sphinx3 0 -> 53,602; soplex 202 -> 88,456; leslie3d 0 -> 4,815; omnetpp 17 -> 36,103; mcf-1644B
992 -> 45,142 (results_impl/glb/replay/). Global correlation under SRRIP is nearly useless; with
foresight a lot of the global correlation is useful, so replacement matters even more here.

## Queued jobs (results_impl/queue/jobs.txt; 20M warmup + 100M simulated, window 0, 4,096 entries, degree 1,
all with TRIANGEL_TRAIN=global TRIANGEL_TARGETS=2 TRIANGEL_SETS=256)
| priority | ids | outdir | policy |
|---|---|---|---|
| 1 | glb_srrip_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | glb/srrip_s256 | srrip |
| 1 | glb_util_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | glb/util_s256 | util_sampled, SHADOW_WAYS=16, INSERT=brrip |
| 2 | glb_mj_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | glb/mj_s256 | mj |
| 3 | glb_oracle_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | glb/oracle_s256 | oracle, ORACLE_FUTURE=results_impl/glb/future/<trace>.skip0.bin |

Results: `results_impl/glb/<outdir>/skip0/<trace>.txt`. No-prefetch baseline: `results_win/nopf/skip0`.
Per-PC Triangel results for comparison: `results_win/{srrip,mockingjay,oracle}/skip0`,
`results_pred/p5/util_s256/skip0`.

## Limitations
- Results not yet available at the time of writing; the queue had 66 pending jobs (7 slots) when these
  were queued, so the priority-3 oracle runs may not finish inside the 12:45 budget.
- Only five responsive traces; gcc and lbm have no metadata hits and were not run.
- Equal entry count, not equal storage (two targets per entry).
- The oracle future is the same idealisation as before (unbounded first pass, no-prefetch stream);
  under global training its alignment (k-th demand of the trigger) is unchanged and still valid.
- Short-run smoke tests only cover srrip, mj, mj_nobypass, util_sampled and oracle.
