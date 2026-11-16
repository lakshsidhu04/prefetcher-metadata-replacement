# flt: Triangel's ReuseConf / PatternConf training filters (TRIANGEL_FILTER=1)

Group G4, 2026-11-13. Source `prefetcher/triangel_flt.llc_pref` (a copy of `triangel_cfg.llc_pref`
plus this option), binary `bin/bimodal-no-no-no-triangel_flt-lru-1core`, results under
`results_impl/flt/`. Built in a private copy (scratchpad `build_flt`); nothing that already existed
under `Champsim/` was modified.

## Why

The project's prefetcher is "Triangel-style" but trains every PC-localized A -> B pair into the
metadata table, so it really behaves like Triage's structure with SRRIP. Triangel (Ainsworth and
Mukhanov, ISCA 2024) adds per-PC training filters. This option adds them so we can ask whether the
utility-aware replacement results still hold once the table is fed through those filters.

## What is implemented (exact semantics)

Off by default. With `TRIANGEL_FILTER` unset or 0 the binary behaves exactly like `triangel_cfg`
(see Regression). The option works with every `TRIANGEL_POLICY` (srrip, mj, mj_nobypass, oracle,
oracle_reuse, util*, prof).

* **Per-PC confidence.** Each training-table entry (1024 entries, indexed `ip % 1024`, tagged by PC)
  gets `reuse_conf` and `pattern_conf`: 4-bit saturating counters (0..15), set to 8 whenever the
  entry is (re)allocated to a PC. "Reallocated" means the demand miss of PC `ip` found the slot
  invalid or owned by another PC. Threshold: `>= 8`.
* **History Sampler.** 1024 entries, 8-way set associative (128 sets), true LRU (global stamp),
  indexed by a 64-bit multiplicative hash of the trigger line. The hash is independent of the
  metadata table's set hash. Each entry holds {trigger, target, training PC, insertion/update
  time, reused flag}. Time is a global count of training events, warmup included.
* **Training event.** Same condition as the base code: a demand LLC miss to line B by PC p whose
  training entry is owned by p and whose last miss line A != B. On each event:
  1. Look up A in the sampler. If found (a sampler hit): `reuse_conf(p) += (now - time <
     TRIANGEL_SETS*16) ? +1 : -1`; `pattern_conf(p) += (stored target == B) ? +1 : -1`; then the
     entry takes target B, time now, PC p, reused = true, and becomes MRU.
  2. If not found: insert with probability `min(1, 1024 / (TRIANGEL_SETS*16))`, which is 1/4 at
     4,096 entries. The decision uses a fixed-seed xorshift64 PRNG (seed 0x9E3779B97F4A7C15) that
     is advanced only on sampler misses, so runs are reproducible. The victim is an invalid way,
     else the LRU way. If the victim is valid and was never found again (`reused == false`), its
     PC's `reuse_conf` is decremented, if that PC still owns its training entry.
  3. **Reuse gate.** The metadata table is trained with A -> B (find_or_allocate plus target write)
     only if `reuse_conf(p) >= 8` after step 1/2. The same gate covers the util_sampled /
     util_dual shadow (it models the table's insertions) and Mockingjay's training on re-training
     hits (mj_hit inside find_or_allocate). A blocked event leaves the table untouched.
* **Pattern gate.** A metadata lookup hit still counts as a hit and still updates replacement
  state (rrpv = 0 / mj_hit / stamp, hit_count). Its prefetch is issued only if `pattern_conf` of
  the entry's training PC is >= 8. If that PC no longer owns a training entry, the prefetch is
  allowed. The entry's "training PC" is a new field `train_pc`: the PC that last wrote the entry's
  target, updated on every allocation and every re-training. (The existing `pc` field keeps its
  meaning, the allocating PC, because `prof`'s profiling run uses it.)
* **Degree > 1.** Every chained prefetch goes through the same pattern gate. A suppressed
  prefetch, at the first level or at any chained level, ends the chain, because its target is the
  untrusted prediction the chain would follow. The chained lookup that found the suppressed entry
  still counts as a lookup/hit, as in the base code.
* **Stats.** With the filter on, the header line gets a `[Triangel filter: ...]` suffix, and the
  final stats get one extra line (ROI only, like the other counters):
  `FILTER_TRAIN_EVENTS` (training events seen), `FILTER_REUSE_BLOCKED` (events not trained because
  reuse_conf < 8), `FILTER_PATTERN_SUPPRESSED` (lookup hits / chain steps whose prefetch was
  suppressed by pattern_conf), `SAMPLER_HITS`, `SAMPLER_INSERTS`, `SAMPLER_UNREUSED_EVICTIONS`,
  and at the end of the run the number of owned training entries with reuse_conf / pattern_conf
  >= 8 (`END_PCS_REUSE_OK`, `END_PCS_PATTERN_OK`).

## Assumptions

* The reuse/pattern updates on a sampler hit go to the current training PC p, even if the sampler
  entry was inserted by a different PC (as specified).
* The reuse window counts training events, while Triangel's compares against Markov-table
  capacity. With prob-1/4 sampling, a sampler entry lives about 4 x 1024 = 4,096 training events,
  roughly the window it judges.
* A sampler entry that was hit at least once is not penalised when it is later evicted.
* The oracle (`TRIANGEL_POLICY=oracle`, degree 1) still decides with the recorded future of useful
  lookups (computed from the unfiltered, PC-localized degree-1 training of triangel_cfg). The filter
  can block a training the oracle's future assumed, or suppress a prefetch the oracle counted as
  useful. So "oracle + filter" is the oracle's replacement decisions applied to a filtered table,
  not an oracle for the filtered system.
* The counters reset only on training-entry reallocation. No periodic decay.

## Differences from the published Triangel

Left out: the Second-Chance Sampler (the second chance for PCs with low pattern confidence), the
Metadata Reuse Buffer, set-dueling partition sizing of the Markov table within the LLC (our table
has a fixed size: 4,096 entries in every queued run), and Triangel's lookahead / degree
control driven by the confidences. The confidence counter widths, initial value and threshold
follow the task spec (4 bits, init 8, >= 8), not the paper's exact constants. The sampler size
and associativity (1024 x 8-way) and its insertion-probability rule are fixed. Triangel's Markov
table, by contrast, is up to about 1 MB with tens of thousands of entries, and its sampler
probability scales with that size.

## Regression (filter off == triangel_cfg)

1M warmup + 4M simulated instructions, 482.sphinx3-1522B, TRIANGEL_SETS=256, each run in its own
directory. I diffed old (`bin/bimodal-no-no-no-triangel_cfg-lru-1core`) against new after
removing "Simulation time" lines:

| config | diff of stdout | triangel_joint_dist.csv |
|---|---|---|
| TRIANGEL_POLICY=srrip | identical (0 lines) | identical (cmp) |
| TRIANGEL_POLICY=mj | identical | identical |
| util_sampled, SHADOW_WAYS=16, INSERT=brrip | identical | identical |

The header line is unchanged when the filter is off. Evidence: `regression/old_*.txt`,
`regression/new_*.txt`, `regression/diff_*.txt` (empty).

## Smoke test (filter on), same short run

| run (sphinx3 unless noted) | lookups | hits | issued | useful | bypass | events | reuse-blocked | pattern-suppr. | sampler hits | IPC |
|---|---|---|---|---|---|---|---|---|---|---|
| srrip, filter off (ref) | 45569 | 4 | 4 | 0 | 0 | - | - | - | - | 0.678439 |
| srrip | 45569 | 286 | 286 | 85 | 0 | 44066 | 42171 | 0 | 0 | 0.679044 |
| mj | 45569 | 342 | 342 | 143 | 0 | 44007 | 42118 | 0 | 0 | 0.679564 |
| util_sampled (final predictor) | 45569 | 385 | 385 | 204 | 0 | 43947 | 42045 | 0 | 0 | 0.680217 |
| oracle | 45569 | 1196 | 1196 | 893 | 1238 | 43252 | 41318 | 0 | 0 | 0.687483 |
| srrip, degree 4 | 46194 | 923 | 923 | 84 | 0 | 44066 | 42166 | 0 | 0 | 0.679266 |
| srrip, 605.mcf_s-1644B | 153713 | 3962 | 3962 | 476 | - | 122803 | 122794 | 0 | 0 | 0.148146 |

Hits / issued / useful / bypasses are consistent (issued == hits at degree 1 when nothing is
suppressed, useful <= issued, bypasses only under the oracle). On the short sphinx3 run the filter
even raises hits: blocking the stream of never-reused insertions keeps the few reusable entries
from warmup resident.

**Main observation: in every short run the History Sampler had 0 hits.** So reuse_conf only
ever decreases (unreused evictions), and after warmup about 95-99% of training events are blocked.
pattern_conf never moves, so the pattern gate never fires. I checked that this is a property of the
streams, not a bug:

* A debug build (`triangel_fltdbg`, not installed; output in `regression/dbg*.txt`) tracked every
  trigger's previous training time with an unbounded map. In mcf (1M+2M instr, 80K events) every
  re-occurrence of a trigger is >= 2^12 = 4,096 training events after the previous one, mostly
  8K-64K. In sphinx3 (4M instr) 39,938 of 40,000 triggers are first occurrences, and the repeats
  are >= 16K events apart. The sampler (1024 entries at 1/4 insertion probability, about 4,096
  events of reach) cannot see them, and Triangel's own rule (`now - time < 4096`) would count them
  as not reusable anyway.
* omnetpp and xalancbmk short runs also show 0 sampler hits (`regression/p_*.txt`).
* A unit test compiles the exact filter block extracted from `triangel_flt.llc_pref` lines
  174-318 (`regression/unit_test/`). It checks: hit -> both counters ++, target change -> pattern--,
  reuse outside the window -> reuse--, pattern gate blocks at 7 and allows at 8, unowned PC allowed,
  an unreused LRU eviction decrements its owner's reuse_conf, the LRU way is the victim, insertion
  fraction 0.2554 at 4,096 entries (expect 0.25), saturation at 0/15, and the blocked-event count.
  All pass (`fails=0`).

Expectation for the 100M runs: at 4,096 entries Triangel's reuse filter will block most training
on these traces, and the table will be close to frozen with whatever survives. The full runs'
FILTER line shows whether any sampler hits appear over 100M instructions. The pattern gate is
verified only by the unit test, not by an observed simulation.

## Queued jobs (results_impl/queue/jobs.txt, appended 11:06 IST)

All jobs: 20M warmup + 100M, window skip 0, TRIANGEL_SETS=256 (4,096 entries), degree 1,
TRIANGEL_FILTER=1, via `results_impl/run.sh ... triangel_flt <trace> 0 ...`.

| prio | job ids | outdir | policy env |
|---|---|---|---|
| 1 | flt_srrip_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | flt/srrip_s256 | TRIANGEL_POLICY=srrip |
| 1 | flt_util_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | flt/util_s256 | util_sampled, SHADOW_WAYS=16, INSERT=brrip |
| 2 | flt_mj_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | flt/mj_s256 | TRIANGEL_POLICY=mj |
| 2 | flt_oracle_{mcf1644,sphinx3,soplex,leslie3d,omnetpp} | flt/oracle_s256 | oracle, ORACLE_FUTURE=results_win/future/<trace>.skip0.bin |

The traces are 605.mcf_s-1644B (listed first in each priority), 482.sphinx3-1522B, 450.soplex-92B,
437.leslie3d-273B and 620.omnetpp_s-874B. Outputs: `results_impl/flt/<outdir>/skip0/<trace>.txt`.
Compare with the unfiltered runs: `results_win/{nopf,srrip,mockingjay,oracle}/skip0/` and
`results_pred/p5/util_s256/skip0/`.

Queue incident: my first append (11:05) produced 4 malformed lines. zsh did not word-split the trace
list, so the job ids contained "/" and the command started with a trace name. All four were
cancelled through `cancel.txt` before any started. The ids are
`flt_{srrip,util,mj,oracle}_/Users/lakshsidhu/ACA/Champsim/results_impl/run.sh`. The 20 correct
lines were appended afterwards with `regression/enqueue.sh` (bash).

## Limitations

* The pattern gate and the sampler hit path were exercised only by the unit test. No short
  simulation produced a sampler hit.
* The parts of Triangel listed above are not modelled. In particular, without set-dueling sizing
  the reuse window stays at 4,096 entries, much smaller than in the paper, and that is what makes
  the reuse filter so aggressive here.
* Oracle + filter is not a true oracle for the filtered system (see Assumptions).
* No results had been collected when this note was written. Analysis of the 100M runs is still to
  be done.
