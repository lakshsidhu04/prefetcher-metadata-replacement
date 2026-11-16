# hk: Hawkeye (Triage) and mj_util metadata replacement

Source: `prefetcher/triangel_hk.llc_pref` (copy of `triangel_cfg.llc_pref` plus two policies).
Binary: `bin/bimodal-no-no-no-triangel_hk-lru-1core` (built in a private copy with
`./build_champsim.sh bimodal no no no triangel_hk lru 1`, 2026-11-13 11:01 IST).
Everything except the metadata replacement decision is unchanged: training table, lookup on every
LLC demand access, cross-page prefetch, credit through the metadata word, degree-N chain.

## TRIANGEL_POLICY=hawkeye

Triage's metadata replacement (Wu et al., MICRO 2019), i.e. Hawkeye (Jain and Lin, ISCA 2016)
applied to the metadata table, written after the CRC-2 Hawkeye code.

- New per-entry fields: `hk_rrpv` (3 bits, 0..7, separate from the SRRIP `rrpv` whose max is 3) and
  `hk_pc` (predictor index of the PC of the entry's last access, used for detraining).
- PC predictor: 2048 3-bit saturating counters, index `hk_index(pc) = (pc ^ pc>>11 ^ pc>>22 ^ pc>>33) & 2047`.
  A counter that has never been trained predicts friendly. The first training of a counter (up or
  down) sets it to 4 and does nothing else, as CRC-2's `increase`/`decrease` do for an unseen
  signature. Afterwards up = +1 (sat. 7), down = -1 (sat. 0). Friendly iff counter >= 4.
- OPTgen on every 8th set (`set % 8 == 0`): per sampled set a 128-quantum occupancy vector
  (8 x 16 ways), a quantum clock, and a 128-entry (8 x 16) fully associative history
  (trigger line -> last quantum, PC index), LRU by last quantum. Each access to the set takes the
  current quantum `now` and then advances the clock by one. On an access to trigger X:
  - X in history and `now - last < 128`: OPT hit iff every occupancy slot in [last, now) is < 16.
    On a hit those slots are incremented and the stored PC trains up; otherwise it trains down.
  - X in history but `now - last >= 128`: stored PC trains down.
  - X not in history: take an invalid entry or else the LRU one; an evicted valid entry trains its
    PC down (this is the task's specification; CRC-2 itself just drops it).
  - Then record (X, now, current PC index) and set occupancy[now % 128] = 0.
- Access points (identical to where the `mj` policy calls Mockingjay, so the access stream is the
  same as the Mockingjay baseline's): a training update that finds the trigger resident and an
  insertion in `find_or_allocate` (PC = the training PC), a lookup hit in `llc_prefetcher_operate`
  (PC = demand ip), and each chained hit at degree > 1 (PC = demand ip). OPTgen training happens
  before the prediction is read, as in CRC-2.
- Hit: `hk_rrpv = 0` if the current PC is friendly, else 7; `hk_pc` = current PC.
- Insertion: friendly -> `hk_rrpv = 0` and every other valid entry of the set with `hk_rrpv < 6` is
  aged by one; averse -> `hk_rrpv = 7`. `hk_pc` = inserting PC.
- Victim: an invalid way; else the lowest way with `hk_rrpv == 7`; else the entry with the largest
  `hk_rrpv` (ties: the last such way, CRC-2's `>=` scan), whose `hk_pc` then trains down (CRC-2
  detrains when it has to evict a line predicted friendly). No bypass.
- Output: header says `Hawkeye (Triage) metadata replacement`; final stats add a line
  `HAWKEYE_OPTGEN: sampled_accesses A reaccesses_in_window R opt_hits H OPT_HIT_RATE: H/A% (of reaccesses H/R%) INSERTIONS: I FRIENDLY_FRACTION: F%`
  (ROI only).

Differences from published Triage/Hawkeye (assumptions):
- The hash is a simple XOR fold, not CRC-2's CRC. One predictor (no separate prefetch/demand
  predictors: the metadata table has no prefetch accesses).
- The "cache" OPTgen models is the metadata table set (16 ways of trigger->target entries), and an
  "access" is a metadata access (training update/insertion or lookup hit), not an LLC access.
  Lookups that miss the table do not feed OPTgen (mirrors the Mockingjay baseline's access stream,
  as the task requires). Triage also partitions LLC ways dynamically for metadata; this does not:
  the table is the fixed 4,096-entry structure of all project results.
- The history size (128 entries per sampled set) and the sampled-set rate (1/8) follow the task;
  CRC-2 uses a different sampler organisation.

## TRIANGEL_POLICY=mj_util ("reuse x utility")

Runs the `mj` machinery unchanged (sampler, RDP, set clocks, ETR aging every 8 accesses, ETR update on
hits, at exactly the same access points) and the `util_sampled` shadow predictor (shadow of
`TRIANGEL_SHADOW_WAYS` ways, default 64, on every 8th set; `util_score` in 1/4096 units) together.
Internally it sets `g_util` and `g_util_sampled`, so the shadow trains on every training event of a
sampled set, metadata words carry the signature, and the `PRED_SIGNATURES_TRAINED` line is printed.

- Keep-priority of an entry = `util_score(sig) / (|etr| + 1)`, compared exactly by
  cross-multiplication in 64-bit integers (`sa*(|eb|+1) < sb*(|ea|+1)`), so no rounding.
- Victim: an invalid way; else the lowest keep-priority; ties: larger |etr|, then etr < 0, then
  lowest way.
- Admission: the insertion's priority is `util_score(util_sig(pc)) / (pred_etr + 1)` (pred_etr from
  Mockingjay's RDP for the insertion signature, always >= 0). It is bypassed if strictly lower than
  every resident's (i.e. lower than the victim's), except in sampled sets (`set % 8 == 0`), which
  always admit. Mockingjay's own bypass rule (`pred_etr > max |etr|`) is not used.
- The inserted entry gets `etr = pred_etr`, as in `mj`. `TRIANGEL_INSERT` has no effect (no RRPV).
- Header says `Mockingjay x utility (mj_util, sampled-shadow-trained)` plus the shadow description.

## Regression (2026-11-13 ~11:01 IST)

482.sphinx3-1522B, 1M warmup + 4M simulated, TRIANGEL_SETS=256, each run in its own directory, old
binary `bin/bimodal-no-no-no-triangel_cfg-lru-1core` vs new `triangel_hk`. After removing lines with
"Simulation time", `diff` reported no difference at all (header included) for:
- TRIANGEL_POLICY=srrip
- TRIANGEL_POLICY=mj
- TRIANGEL_POLICY=util_sampled TRIANGEL_SHADOW_WAYS=16 TRIANGEL_INSERT=brrip
Outputs: `results_impl/hk/regression/{old,new}_{srrip,mj,util}.txt`.

Smoke tests (same short run; `regression/new_hk.txt`, `new_mjutil.txt`, `new_hk_deg4.txt`):

| policy | IPC | lookups | hits | issued | useful | bypasses | extra |
|---|---|---|---|---|---|---|---|
| srrip (ref) | 0.678439 | 45569 | 4 | 4 | 0 | 0 | |
| mj (ref) | 0.678434 | 45569 | 3 | 3 | 0 | 25869 | |
| util_sampled (ref) | 0.67899 | 45569 | 249 | 249 | 92 | 16861 | |
| hawkeye | 0.690158 | 45569 | 2130 | 2130 | 1273 | 0 | OPTgen 110/110 re-accesses OPT hits; 4.5% of insertions friendly |
| hawkeye deg 4 | 0.691605 | 49607 | 6021 | 6021 | 1580 | 0 | 9.1% OPT hit rate; 4.9% friendly |
| mj_util (shadow 16) | 0.678623 | 45569 | 185 | 185 | 49 | 22019 | |

Observations (short run only, not a result): Hawkeye inserts 95% of entries at RRPV 7, so averse
insertions churn through one way while the few friendly entries stay; this protects them far better
than SRRIP on this 4M window. In OPTgen every re-access within the 128-quantum window was an OPT hit,
i.e. the window, not occupancy, is what limits it here; most PCs train averse because their triggers
fall out of the 128-entry history before recurring. Whether this holds at 100M is what the queued
jobs measure.

## Queued jobs (appended to results_impl/queue/jobs.txt at 11:02 IST)

Standard config: 4,096 entries (TRIANGEL_SETS=256, 16 ways), window skip 0, 20M warmup + 100M.

- P1 `hk_hawkeye_{mcf1644,sphinx3,soplex,leslie3d,omnetpp,mcf665,libquantum,xalancbmk,gcc,lbm}`
  -> `hk/hawkeye_s256`, `TRIANGEL_POLICY=hawkeye TRIANGEL_SETS=256`
- P1 `hk_mjutil_{mcf1644,sphinx3,soplex,leslie3d,omnetpp,mcf665,libquantum,xalancbmk}`
  -> `hk/mjutil_s256`, `TRIANGEL_POLICY=mj_util TRIANGEL_SETS=256 TRIANGEL_SHADOW_WAYS=16`
- P2 `hk_hawkeyedeg4_{mcf1644,sphinx3,soplex,leslie3d,omnetpp,mcf665}`
  -> `hk/hawkeye_deg4_s256`, `TRIANGEL_POLICY=hawkeye TRIANGEL_SETS=256 TRIANGEL_DEGREE=4`

Compare against `results_win/{nopf,srrip,mockingjay,oracle}/skip0`, `results_pred/p5/util_s256/skip0`
(final predictor) and, for degree 4, `results_pred/p5/deg4_{srrip,mj,util}/skip0`.

## Limitations

- Results were not available when this note was written; only 4M-instruction smoke runs on one
  trace have been checked.
- The Hawkeye port is a faithful-in-structure model, not a line-by-line copy of CRC-2 (hash,
  sampler organisation, single predictor, no Triage way partitioning; see above).
- mj_util's combined score is a heuristic of the project's evaluation plan; it was not tuned.

## Correction by the coordinating session (2026-11-13, 11:07-11:14 IST)

Checked against the CRC-2 Hawkeye code (hawkeye_final.cc), the first version differed on four points, all of
which push metadata PCs toward "averse": (1) a counter's first training only set it to 4 (CRC-2 sets 4, then applies
the update, so 5 or 3); (2) a trigger dropped from the OPTgen history by LRU trained its PC down (CRC-2 does not);
(3) evicting a friendly entry detrained its PC in every set (CRC-2: sampled sets only); (4) a friendly insertion aged
the other friendly entries without CRC-2's saturation rule (no aging while one of them is at RRPV 6), which loses
their age order. The 7 hawkeye jobs already running were cancelled (exit -15 in finished.txt; partial outputs in
hawkeye_s256_cancelled_1107/) and re-queued as hk2_* with the CRC-2-faithful code; the hawkeye-deg4 jobs had not
started and were re-queued as hk2_hawkeyedeg4_*. mj_util is untouched (old and new binaries give identical output on
a 3M-instruction soplex run) and its runs were kept.

Short runs (1M warmup + 4M, sphinx3) showed the difference matters: first version IPC 0.6902, 2,130 metadata hits,
4.5% of insertions friendly; CRC-2 version IPC 0.6784 (= SRRIP), 153 hits, 10.8% friendly. Adding back only (2)
(TRIANGEL_HK_EVICT_TRAIN=1) does not recover it (106 hits), so the first version's gain comes from (1), (3) or (4).
The first version is kept as binary tag `triangel_hkv` (source prefetcher/triangel_hkv.llc_pref, = the agent's
scratch copy) and queued as a sensitivity variant (hkv_hawkeye_*, outdir hk/hawkeyev_s256, eight traces, priority 2).
The primary Hawkeye result is the CRC-2-faithful one (hk/hawkeye_s256, hk/hawkeye_deg4_s256).
