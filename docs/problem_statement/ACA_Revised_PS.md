# Utility-Aware Replacement for Prefetcher Metadata: Revised Problem Statement

ACA Project, G4 · October 14, 2026

## Summary

We will build and evaluate a metadata replacement policy for temporal prefetchers that evicts entries by the downstream prefetch utility they produce, not by how often they are hit. Stage 1 of the original plan is done: in a Triangel-style LLC prefetcher built in ChampSim, hit count and utility are almost uncorrelated (under SRRIP, 0.23% of metadata hits produced a useful prefetch). The remaining work is, in order: harden the baselines, build an offline utility oracle to bound the opportunity, build a profile-free online predictor that approximates it, and measure how much metadata storage the policy recovers at equal performance.

## Motivation and research gap

Temporal prefetchers are limited by how much address-correlation metadata they can store, so which entries they keep is a first-order design decision, yet it has been inherited from data-cache replacement.

- **Triangel** (Ainsworth and Mukhanov, ISCA 2024) replaced Triage's Hawkeye-based metadata policy with SRRIP after the more sophisticated policy gained under 0.25% performance.
- **Prophet** (Li et al., ISCA 2025) argued the likely reason: reuse-based policies predict reuse distance, which is a poor proxy for metadata, and none ask whether a hit yields a useful prefetch.
- **Gap:** no published work isolates a utility-driven replacement policy as a standalone mechanism, makes it practical without offline profiling, or generalizes it across temporal prefetchers. Prophet uses the idea only as one part of a larger profile-guided design. This has not yet been checked against the full literature; see the risks section.

Here, utility means the number of useful prefetches an entry generates, where a prefetch is useful if its line is demanded before eviction and would otherwise have missed.

## Problem statement and research questions

Temporal prefetchers are constrained by metadata capacity, yet existing replacement policies keep entries based on reuse rather than on whether a reused entry produces a useful prefetch. The project asks four questions:

1. **Mismatch.** How weakly do metadata hit count and downstream utility correlate, and does a reuse-based policy (Mockingjay) change that?
2. **Opportunity.** How much performance, or how much metadata storage, would an oracle that evicts by utility recover over SRRIP?
3. **Practicality.** Can a profile-free online predictor, using only runtime information, recover a useful share of the oracle's gain?
4. **Generality.** Does the gain hold across temporal prefetchers and trace suites, and how much metadata can be removed at equal performance?

The contribution is framed as a storage-reduction mechanism, not only a better replacement policy.

## Work completed so far

Stage 1 is complete and a Mockingjay baseline is built; both show that hit count is a weak guide to utility, but the Mockingjay comparison is not yet a clean test.

**Infrastructure**

- A Triangel-style LLC temporal prefetcher in ChampSim: per-PC last-miss training, a 256-set by 16-way trigger-to-target table (4,096 entries), and a switchable SRRIP or Mockingjay replacement policy. It is a simplified model and does not include Triangel's training filters or LLC way-partitioning.
- Per-entry utility attribution: the entry id is carried through prefetch issue, cache fill and the later demand hit, so each entry's lifetime (hit count, useful count) is logged to CSV.
- Three defects in the original design sketch were fixed: self-targeting entries, utility credited in the wrong set, and training on hits as well as misses. The last one had made over 99% of hits useless.
- A `-skip_instructions` option, so each trace can be run at several windows, and a memory-intensity ranking of 15 DPC-3 traces by LLC MPKI.

**Stage 1 results (10M instructions, five traces).** On soplex, omnetpp and xalancbmk, 100% of entries that were hit produced zero useful prefetches. On mcf it was 99.6% (Pearson r = 0.066), and lbm had no repeat hits at all.

**SRRIP vs Mockingjay (ten traces, 20M warmup, 100M simulated, pooled)**

| Metric | SRRIP | Mockingjay |
| --- | --- | --- |
| Entries logged | 145,471 | 100,683 |
| Metadata hits | 311,761 | 440,521 |
| Useful prefetches | 706 | 76,849 |
| Useful prefetches per metadata hit | 0.23% | 17.4% |
| Spearman correlation, hits vs utility | 0.12 | 0.17 |

IPC differences are small: Mockingjay gains 2.06% on sphinx3, 0.49% on soplex and 0.12% on libquantum, and is within 0.05% on the rest. Most of Mockingjay's extra useful prefetches come from sphinx3 and soplex.

**Not yet done.** The same comparison has been run at five windows per trace (80 runs, finished), but those results have not been analysed. Mockingjay also bypasses insertions it predicts are dead, so its higher useful count may come from admission, not eviction. That needs separating before it is cited.

## Plan

Work runs in four phases, with the oracle built before any predictor, and three gates decide whether each next phase is worth doing.

```
Done: Stage 1 and the Mockingjay baseline
  Prefetcher, utility logging and the hit-versus-utility measurement are built and run.
      |
      v
Phase 1: Harden the baselines
  Analyse the five-window runs and add Mockingjay without bypass, to split eviction from admission.
  Make table size and policy build options; add GAP traces and choose workloads by metadata hits.
      |
      <> Gate A: per-entry utility varies enough to be worth predicting
      |
      v
Phase 2: Utility oracle
  Define utility, record the demand stream, and replay it with future-aware eviction and admission.
  Report the oracle gain over SRRIP and Mockingjay in IPC and in table size at equal IPC.
      |
      <> Gate B: the oracle gain justifies a predictor, against a threshold agreed beforehand
      |
      v
Phase 3: Profile-free utility predictor
  Predict utility from the trigger PC or region, learned online from useful and issued counts.
  Compare with an oracle-trained predictor, and test utility-only against reuse x utility.
  Add admission control with exploration in sampled sets; measure accuracy against the oracle.
      |
      <> Gate C: the predictor recovers a useful share of the oracle gain
      |
      v
Phase 4: Generalize and measure storage
  Apply to a Triage-style prefetcher and one low-storage successor such as ICP, on SPEC and GAP.
  Sweep table size from 1/16x to 2x; report storage saved at equal IPC and compare with Prophet.
```

Phases 2 to 4 follow the original problem statement. Phase 1 is new: the current SRRIP and Mockingjay comparison is confounded, and the oracle needs a parameterized table size and clean baselines to be meaningful.

**What each phase delivers**

1. **Harden the baselines.** One table comparing SRRIP, Mockingjay and Mockingjay without bypass across every trace window, and a build that switches policy and table size by a flag.
2. **Utility oracle.** An entry's utility is the number of useful prefetches it produces before its next eviction, where useful means the line is demanded before eviction and was not already resident. It is computed offline from a recorded LLC demand stream, then replayed to drive eviction and admission. Because prefetching changes the stream, this is an approximation, so we first check that it reproduces a known policy's results before trusting it.
3. **Predictor.** A small table indexed by the entry's trigger PC or region, trained online without profiling. Two training methods are compared: imitating the oracle, as the original PS describes, and learning directly from useful versus issued prefetches. Admission is gated, with some sampled sets always admitting so the predictor keeps getting feedback.
4. **Generalize and measure.** The same policy on a second and third prefetcher, a table-size sweep, and the storage-at-equal-IPC result as the headline.

**Gate thresholds** are to be agreed before the runs. One example for Gate B: the oracle matches SRRIP's IPC with a table at least 2x smaller, or gains a fixed IPC margin on several traces. If the gate fails, the finding is reported as a bounded result and the project stops at the oracle. Dates are for the team to set.

## Evaluation plan

Every result compares the same six policies on the same traces and windows, so each design choice can be isolated.

| Policy | Eviction and admission rule | Role |
| --- | --- | --- |
| SRRIP | Re-reference prediction value | Baseline used by Triangel |
| Mockingjay | Predicted reuse distance, with bypass | Strongest reuse-only baseline |
| Mockingjay without bypass | Predicted reuse distance, always insert | Separates eviction from admission |
| Utility-only | Predicted utility | Tests the PS hypothesis alone |
| Reuse × utility | Product of both predictions | Tests whether combining helps |
| Oracle | Future utility from a recorded trace | Upper bound |

**Metrics**

- IPC speedup and LLC load misses at a fixed metadata budget.
- Useful prefetches per metadata hit and per prefetch issued.
- Predictor accuracy against the oracle's eviction and admission decisions.
- Metadata storage in KB, including the predictor's own tables, at equal IPC.

**Workloads.** The memory-intensive DPC-3 traces already selected by LLC MPKI, each at five trace windows, plus GAP graph traces. Traces whose metadata is never hit (leslie3d, lbm in current runs) are reported but excluded from averages.

**Sensitivity.** Table size swept from 1/16x to 2x the current 4,096 entries, which covers more than an order of magnitude.

**Generalization.** The same policy applied to a Triage-style prefetcher and one low-storage successor such as ICP. Prophet is compared qualitatively unless a faithful reimplementation turns out to be feasible.

## Risks and open decisions

The largest risk is that IPC headroom is small, which is why the headline result is storage saved at equal performance.

- **Small IPC headroom.** Mockingjay is within 0.05% of SRRIP on most traces. If the oracle also gains little, the contribution has to be the storage result.
- **Few useful traces.** Several traces show zero metadata hits or zero useful prefetches under SRRIP, so conclusions rest on a handful of workloads. GAP traces are needed to widen this.
- **Simplified prefetcher.** Our prefetcher is Triangel-style, not Triangel. Results may shift with the real design, and the report should say so.
- **Oracle circularity.** Prefetching changes the access stream the oracle is computed from. The oracle will be an approximation built from a recorded stream, and we will state how far it can be trusted.
- **Credit attribution.** A useful prefetch is credited to the entry that issued it, even if another entry would have fetched the same line. Credit for evicted entries is counted separately as orphaned hits.
- **Short simulations.** Runs are 100M instructions on one core. Four-core runs are out of scope unless time allows.
- **Novelty.** Not yet checked against the full literature, including Prophet and any later metadata-replacement work.

**Open decisions**

- Oracle definition: how a useful prefetch is scored when the same line could be fetched by two entries.
- Predictor signature: trigger PC, trigger region, or both.
- Predictor training: imitate the oracle (the original PS approach) or learn directly from observed useful and issued counts, or compare both.
- Whether to implement Triage and ICP ourselves or use existing code.

## References and team

- Sam Ainsworth and Leonid Mukhanov. Triangel: A high-performance, accurate, timely on-chip temporal prefetcher. ISCA 2024. doi: 10.1109/ISCA59077.2024.00090.
- Ming Li et al. Profile-guided temporal prefetching. ISCA 2025. doi: 10.1145/3695053.3731070. arXiv:2506.15985.
- Akanksha Jain and Calvin Lin. Back to the future: Leveraging Belady's algorithm for improved cache replacement. ISCA 2016.
- Ishan Shah, Akanksha Jain and Calvin Lin. Effective mimicry of Belady's MIN policy. HPCA 2022.

**Team:** Ojas Varshney (CS23BTECH11042), Lakshdeep Singh (CS23BTECH11031), Aditya Kolgane (CS23BTECH11002), Tanishq Chirame (CS23BTECH11013).
