# odmr: Outcome-Driven Metadata Replacement (2026-11-13)

Source `prefetcher/triangel_odmr.llc_pref` (copy of `triangel_cfg.llc_pref` plus two policies), binary
`bin/bimodal-no-no-no-triangel_odmr-lru-1core`, built in a private copy. With the new policies off, output is
identical to `triangel_cfg` for srrip, mj, util_sampled (16 ways, brrip) and oracle (1M + 4M instructions, sphinx3,
checked with a bash regression script).

## Idea

Every metadata replacement policy in the project, and in the literature we know (SRRIP in Triangel, Hawkeye in
Triage, Mockingjay), rewards an entry for being *looked up*. The project's first finding is that lookups are a poor
proxy for value: under SRRIP 96% of metadata hits land on entries that never produce a useful prefetch, and over
99% of issued prefetches target lines already in the LLC. The diagnosis of the utility predictor was that it cannot
observe utility, so it learns reuse instead.

ODMR uses the signal that *is* observable per entry: the outcome of the prefetch the entry just issued, which the
simulator (and real hardware, with the entry id carried in the prefetch's metadata, as here) attributes to the
issuing entry. It has three parts:

1. **Deferred promotion.** A lookup hit does not protect an entry. The entry is promoted to RRPV 0 only when a demand
   later hits the line it prefetched (credit time), and its 2-bit utility confidence `uc` rises. An unproven entry
   that hits only moves one RRPV step closer (probation), so it stays long enough for its prefetch to resolve.
2. **Redundancy as negative evidence.** If the entry's prefetch finds its line already in the LLC, the hit could not
   create value: `uc` falls and, once it reaches 0, the entry goes to the distant RRPV. A reuse policy does the
   opposite (a hit protects). A wasted prefetch (line evicted unused) also lowers `uc`.
3. **Confidence-gated eviction.** The victim is an entry at the distant RRPV with `uc` 0; a proven entry that reaches
   the distant RRPV loses one `uc` instead (confidence decays when the entry stops being useful).

Insertion is BRRIP-style (distant except every 32nd). `odmr_util` additionally places new entries at max-1 unless
the util_sampled shadow predictor has scored the training PC below its prior (it has seen the PC's pairs fail to
repeat): the per-PC predictor is used only for placement, per-entry outcomes decide everything else.

Cost: 2 bits of `uc` per entry, on top of SRRIP's 2-bit RRPV (plus the shadow for odmr_util). No PC table, no sampler.

## Short-run smoke test (2M warmup + 6M, 4,096 entries)

| trace | SRRIP IPC | ODMR IPC | ODMR useful / SRRIP useful |
| --- | --- | --- | --- |
| sphinx3 | 0.6880 | 0.7017 | 2,230 / 0 (73% of hits useful) |
| mcf-1644B | 0.14833 | 0.14844 | 544 / 75 |

The first `odmr_util` rule (favour PCs scored above the prior) never fired, because the shadow almost never scores a
PC above its prior (the known weakness of the shadow), so it was identical to `odmr`. It was changed before any
full run to "demote PCs scored below the prior".

## Queued runs

- window 0, 4,096 entries: odmr on 8 traces (`odmr/odmr_s256`), odmr_util on the 6 responsive traces (`odmr/odmru_s256`);
- window 0, 16,384 entries: both on sphinx3, soplex, leslie3d (`odmr/odmr_s1024`, `odmr/odmru_s1024`), against the
  earlier 1,024-set sweeps in `results_prof/`;
- all other windows of the 42-point set: odmr (priority 3) and mj_util (priority 3.5, into `hk/mjutil_s256`).

## Novelty caveat

We have not searched the literature for prefetch-outcome-driven *metadata* replacement. Feedback-directed prefetch
throttling (accuracy-based) and prefetch-aware cache replacement for *data* lines (e.g. demoting prefetched lines
that go unused) are well known; applying per-entry prefetch outcomes, including redundancy, to the replacement of
the prefetcher's own correlation table is the part we believe is new here, unverified.
