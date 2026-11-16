# Utility-Aware Replacement for Prefetcher Metadata: Status and Revised Problem Statement

ACA Project, G4 · October 24, 2026

## Summary

We are building and evaluating a metadata replacement policy for temporal prefetchers that evicts entries by the downstream prefetch utility they produce, not by how often they are hit. In a Triangel-style LLC prefetcher built in ChampSim, hit count and utility are almost uncorrelated, and a utility oracle bounds the opportunity: over 42 trace-window points it gains +1.35% IPC over SRRIP where Mockingjay gains +0.36%, and on the traces we swept it needs roughly half the table of Mockingjay for the same IPC. A practical, profile-free predictor recovers part of that, but only about as much as Mockingjay does once its own storage is counted. Phases 1 to 3 are done and Phase 4 is partly done (a size sweep and one extra prefetcher design; the third prefetcher and GAP traces are open).

## Motivation and research gap

Temporal prefetchers are limited by how much address-correlation metadata they can store, so which entries they keep is a first-order design decision, yet it has been inherited from data-cache replacement.

- **Triangel** (Ainsworth and Mukhanov, ISCA 2024) replaced Triage's Hawkeye-based metadata policy with SRRIP after the more sophisticated policy gained under 0.25% performance.
- **Prophet** (Li et al., ISCA 2025) argued the likely reason: reuse-based policies predict reuse distance, which is a poor proxy for metadata, and none ask whether a hit yields a useful prefetch.
- **Gap:** no published work we found isolates a utility-driven replacement policy as a standalone mechanism, makes it practical without offline profiling, or generalizes it across temporal prefetchers. Prophet uses the idea only as one part of a larger profile-guided design. We have not checked this against the full literature (see risks).

Utility means the number of useful prefetches an entry generates, where a prefetch is useful if its line is demanded before eviction and would otherwise have missed.

## Research questions and where they stand

| Question | Status | Answer so far |
| --- | --- | --- |
| 1. Mismatch: how weakly do hit count and utility correlate, and does a reuse-based policy change that? | Answered | Weakly: Spearman 0.12 under SRRIP and 0.17 under Mockingjay (Stage 1, ten traces, measured before the cross-page fix). Mockingjay raises useful prefetches per metadata hit from 0.66% to 21.6%, but IPC changes little. |
| 2. Opportunity: how much would a utility oracle recover over SRRIP? | Answered | +1.35% IPC geomean over 42 trace-window points (Mockingjay +0.36%); about half the table of Mockingjay for equal IPC on soplex and mcf, and nearly so on sphinx3. |
| 3. Practicality: can a profile-free predictor recover a useful share? | Partly | It recovers about as much as Mockingjay (+0.38% vs +0.36% over SRRIP, 42 points) and costs a 12.5% shadow. It does clearly better on sphinx3 and soplex and worse on mcf-1644B and omnetpp. |
| 4. Generality: does it hold across temporal prefetchers and trace suites? | Partly | Holds on a Triage-style chained prefetcher (degree 4) on six traces. No third prefetcher and no GAP traces yet. |

The contribution is framed as a storage-reduction mechanism, not only a better replacement policy.

## Work completed

**Infrastructure.** A Triangel-style LLC temporal prefetcher in ChampSim: per-PC last-miss training, a 256-set by 16-way trigger-to-target table (4,096 entries), and runtime-selectable policy (`srrip`, `mj`, `mj_nobypass`, `oracle`, and the utility predictors) and table size. It is a simplified model and does not include Triangel's training filters or LLC way-partitioning. Per-entry utility is attributed by carrying the entry id through prefetch issue, cache fill and the later demand hit. Several defects of the original design sketch were fixed, and ChampSim's prefetch path was changed to allow cross-page prefetch targets (it silently dropped them); neither changed the conclusions.

**Stage 1: hit count versus utility.** On soplex, omnetpp and xalancbmk, 100% of entries that were hit produced zero useful prefetches under SRRIP. On mcf it was 99.6% (Pearson r = 0.066), and lbm had no repeat hits. Pooled over ten traces, useful prefetches per metadata hit were 0.66% under SRRIP and 21.6% under Mockingjay (after the cross-page fix); IPC was unchanged by the fix. The real limiter is that over 99% of SRRIP's issued prefetches hit lines already resident in the LLC.

**Phase 1: baselines.** Mockingjay without bypass gains the same as Mockingjay (geomean +0.362% against +0.363% over SRRIP across 42 trace-window points), so Mockingjay's benefit is its eviction choice, not admission. Five windows per trace were run (ten traces; windows at 0, 300M, 600M, 900M and 1200M instructions, except gcc and xalancbmk at one window). SRRIP is within +0.009% of no prefetching, so the Triangel-style table with SRRIP does nothing at 4,096 entries in this model. Gate A (per-entry utility varies enough to be worth predicting) was not scored formally; the Stage 1 data and the oracle's gains on six of ten traces are the evidence for it.

**Phase 2: utility oracle.** An offline replay of a recorded LLC demand stream, with a matching in-simulator oracle that evicts the entry whose next useful lookup is furthest away and bypasses insertions that would not be useful sooner. At 4,096 entries:

| Policy | Geomean IPC gain over SRRIP (42 points) | Best traces |
| --- | --- | --- |
| Mockingjay | +0.36% (about 27% of the oracle's gain) | sphinx3 +1.99%, soplex +0.64% |
| Oracle | +1.35% | sphinx3 +3.80%, soplex +2.12%, leslie3d +1.56%, omnetpp +1.35%, mcf-1644B +1.26% |

gcc and lbm have no metadata hits to exploit. Against Mockingjay, the oracle matches Mockingjay's IPC with about half the table (soplex: oracle at 2,048 entries beats Mockingjay at 4,096; mcf-1644B: oracle at 4,096 matches Mockingjay at 8,192; sphinx3: oracle at 2,048 is just below Mockingjay at 4,096). A comparison against SRRIP at equal IPC is nearly vacuous because SRRIP's IPC is flat below 8,192 entries.

*Validity of the oracle.* The offline replay matches the simulator's SRRIP lookups, hits and issued counts but overestimates SRRIP's tiny useful counts by 3 to 5 times, and its useful counts for the oracle are within 0.8 to 1.25 times of the simulator on most traces, about 2 times too high on mcf and far too low on libquantum (cause not found). It is a rough guide; all IPC numbers come from the simulator.

**Gate B (agreed by the team, passed).** Measured against Mockingjay, because SRRIP is flat at these sizes. Pass if either (a) the oracle matches Mockingjay's IPC with a table at least 2x smaller on at least 2 of 3 swept traces, or (b) the oracle beats Mockingjay by at least 1 percentage point at 4,096 entries on at least 3 traces. Result: (a) met on soplex and mcf; (b) met on sphinx3 (+1.24 points), soplex (+1.08) and mcf-1644B (+2.26). The test used three traces at one window; over all 42 points the oracle's lead over Mockingjay is about 1 point on the geomean.

**Phase 3: profile-free predictor.** A small table indexed by a hash of the trigger's training PC predicts an entry's utility; eviction removes the lowest-scoring entry (SRRIP order within ties) and low-scoring insertions are bypassed except in sampled sets, which always admit. Three ways of training it were tried.

| Training method | Result |
| --- | --- |
| From the outcomes of its own prefetches (useful, redundant, wasted) | Fails: under SRRIP-like behaviour the table barely hits on sphinx3 and mcf, so it gets almost no feedback. |
| From a shadow of 1/8 of the sets that sees every training event; a correlation counts as useful if it repeats before the shadow evicts it | Works best. At 4,096 entries on sphinx3, soplex and mcf-1644B: +3.14%, +0.86%, +0.95% with a 64-way shadow (50% of the table); with a 16-way shadow (12.5%) +2.94%, +0.90%, -0.17%. |
| By imitating the oracle's labels | Not a clean upper bound (it varied between +0.48% and +2.83% on sphinx3 across two versions of the code, cause not found). |

Over all 42 trace-window points the 16-way shadow predictor (without BRRIP-style insertion; the version with it has only been run at one window per trace so far, and its all-window rerun is in progress) gains +0.380% against Mockingjay's +0.363% and the oracle's +1.354%: about 28% of the oracle's gain against 27%. It beats Mockingjay on sphinx3 (+2.36% against +1.99%) and mcf-665B, is level on soplex and xalancbmk, and loses on mcf-1644B (-0.06% against +0.16%), omnetpp and libquantum. The first three-trace result (91%, 49% and 44% of the oracle's gain) was the best case.

*Diagnosis.* The shadow labels a pair useful for under 1% of pairs while the oracle labels 17% to 58% useful: a 16-way shadow has the capacity of the table's own sets, so it measures reuse, not utility. Longer shadows see more repeats (mcf reaches +1.85% at 256 ways) but cost twice the table and make sphinx3 collapse to SRRIP's IPC, because every PC then looks useful. BRRIP-style insertion helps slightly everywhere at no cost. A short-plus-long dual shadow beats Mockingjay on four of five traces but needs 38% of the table. leslie3d and omnetpp do not respond to any variant; the oracle gains +1.52% and +1.26% there, and a thrash-resistance hypothesis for leslie3d was tested and not supported. Gate C (a useful share of the oracle gain) is therefore not clearly met.

**Phase 4 so far.**

*Size sweep* (256 to 8,192 entries, 1/16x to 2x, sphinx3, soplex, mcf-1644B, one window each). To match Mockingjay's IPC at 4,096 entries the predictor needs about 0.74x (sphinx3) and 0.66x (soplex) of the table before counting its shadow, and the oracle about 0.56x and 0.28x. With the 12.5% shadow the predictor's net saving is roughly 0.86x and 0.78x. On mcf-1644B the comparison is not meaningful because Mockingjay at 4,096 entries is below SRRIP.

*A Triage-style prefetcher.* We added chained lookups (degree 4): after prefetching a trigger's target, the target is looked up and its own target prefetched, up to four. This is our own approximation of Triage's multi-degree behaviour (no Hawkeye, no dynamic resizing, no training on prefetch hits), and the oracle is not run on it. Over six traces at 4,096 entries the predictor is at least level with Mockingjay on five (sphinx3 +3.22% against +1.97%, soplex +0.97% against +0.32%, mcf-665B +0.20% against +0.02%) and both lose on mcf-1644B. The ordering matches degree 1, but it is the same predictor on the same code, so it is weaker evidence than a separately built prefetcher.

## Plan

```
Done:    Stage 1, Phase 1 (baselines), Phase 2 (oracle), Gate B (passed)
Done:    Phase 3 (predictor): a partial result; Gate C not clearly met
Partial: Phase 4 (generalize)
           done: size sweep on three traces; Triage-style chained prefetcher
           open: third prefetcher (ICP or a substitute), GAP traces,
                 all-window versions of the sweep and the chained prefetcher
```

**Next steps.**

1. Extend the size sweep and the chained-prefetcher results to all trace windows (running).
2. Resolve ICP: the original PS names it without a definition or citation and we could not identify it. Either the team supplies the reference or we substitute another low-storage temporal prefetcher (Streamline, HPCA 2026, is the nearest candidate found, not yet read), which the PS wording ("at least one low-storage successor such as ICP") allows.
3. Obtain GAP traces, or agree that other DPC-3 traces stand in.
4. Explain the unresponsive traces (leslie3d, omnetpp), where the oracle has the most room.
5. Write up. The honest framing is that the oracle shows real headroom (about half the table of Mockingjay for equal IPC) and that a per-PC predictor recovers only a Mockingjay-sized share once its storage is counted. The PS already allows reporting a bounded result if the predictor does not clear Gate C.

## Evaluation plan

Every result compares the same policies on the same traces and windows, so each design choice can be isolated.

| Policy | Eviction and admission rule | Role |
| --- | --- | --- |
| SRRIP | Re-reference prediction value | Baseline used by Triangel |
| Mockingjay | Predicted reuse distance, with bypass | Strongest reuse-only baseline |
| Mockingjay without bypass | Predicted reuse distance, always insert | Separates eviction from admission |
| Utility predictor | Predicted utility from a shadow of sampled sets | The proposed mechanism |
| Reuse × utility | Product of both predictions | Not yet tried |
| Oracle | Future utility from a recorded trace | Upper bound |

**Metrics.** IPC gain over SRRIP at a fixed table size; useful prefetches per metadata hit; table size at equal IPC including the predictor's own storage.

**Workloads.** Ten memory-intensive DPC-3 traces at five windows (42 points); gcc and lbm have no metadata hits and are reported but contribute nothing. No GAP traces are available.

## Risks and open decisions

- **Small IPC headroom.** Even the oracle gains only +1.35% geomean at 4,096 entries, which is why the headline is storage at equal IPC.
- **Predictor storage.** The predictor's shadow is 12.5% of the table at its cheapest useful setting, and the savings measured so far (about 0.66x to 0.74x before it, 0.78x to 0.86x after) are modest. This could erase the storage claim for the predictor.
- **Narrow evidence for Phase 4.** The size sweep covers three traces and one window; the chained prefetcher is the same code with a degree option.
- **Few traces respond.** Conclusions rest on sphinx3, soplex and, partly, mcf; leslie3d and omnetpp are unexplained.
- **Simplified prefetcher.** Our prefetcher is Triangel-style, not Triangel, and our "Triage-style" variant is not Triage.
- **Oracle circularity.** Prefetching changes the stream the oracle is computed from; the oracle is an approximation, validated only roughly (see above).
- **Credit attribution.** A useful prefetch is credited to the entry that issued it; credit for evicted entries is counted separately as orphaned hits.
- **Short simulations.** 100M instructions on one core.
- **Novelty.** Not checked against the full literature, including later metadata-replacement work.

**Open decisions for the team.** What ICP is; whether GAP traces can be obtained; whether to implement Triage itself (we found no public ChampSim implementation); whether to pursue the unresponsive traces or write up now.

## References and team

- Sam Ainsworth and Leonid Mukhanov. Triangel: A high-performance, accurate, timely on-chip temporal prefetcher. ISCA 2024. doi: 10.1109/ISCA59077.2024.00090.
- Ming Li et al. Profile-guided temporal prefetching. ISCA 2025. doi: 10.1145/3695053.3731070. arXiv:2506.15985.
- Akanksha Jain and Calvin Lin. Back to the future: Leveraging Belady's algorithm for improved cache replacement. ISCA 2016.
- Ishan Shah, Akanksha Jain and Calvin Lin. Effective mimicry of Belady's MIN policy. HPCA 2022.

**Team:** Ojas Varshney (CS23BTECH11042), Lakshdeep Singh (CS23BTECH11031), Aditya Kolgane (CS23BTECH11002), Tanishq Chirame (CS23BTECH11013).
