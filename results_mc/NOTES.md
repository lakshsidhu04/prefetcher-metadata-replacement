# Multi-core (4-core) evaluation of the LLC temporal prefetcher (2026-11-14/15)

Setup: 4 cores, no L1/L2 prefetchers (bimodal-no-no-no-<llc>-lru-4core), shared 8 MB LLC (8,192 sets x 16 ways),
metadata table TRIANGEL_SETS=1024 (16,384 entries shared = 4,096 per core, the single-core headline budget),
10M warmup + 50M simulated instructions per core, skip 0, one window. Policies use the report's settings:
util = util_sampled (16 shadow ways, BRRIP insertion), mj_util = 16 shadow ways, odmr = defaults.
Prefetcher sources patched by ../scripts/patch_multicore.py (core-tagged PC, per-core ROI and stats); 1-core
output verified bit-identical before/after (regress/). Weighted speedup WS = sum IPC_shared/IPC_alone with
IPC_alone from single-core no-prefetch runs of the same window (alone/). Oracle/prof are single-core only.
Reproduce: jobs.txt via run_mix.sh / run_alone.sh; summary: python3 summarize.py

Weighted speedup (sum IPC_shared/IPC_alone) and gain over no prefetching
mix   traces                                 no prefetch         SRRIP    Mockingjay  util_sampled          ODMR       mj_util
mix1  sphinx3/soplex/mcf/omnetpp                   2.309        +0.07%        +0.50%        +0.44%        +1.24%        +0.46%
mix6  mcf/omnetpp/xalancbmk/gcc                    3.554        +0.07%        +0.20%        +0.07%        +0.04%        +0.08%
mix3  soplex/mcf/xalancbmk/leslie3d                3.596        +0.03%        +0.10%        +0.34%        +0.78%        +0.22%
mix5  soplex/sphinx3/mcf/lbm                       2.172        +0.06%        +0.37%        +1.46%        +1.28%        +1.30%
mix2  sphinx3/lbm/gcc/libquantum                   2.607        +0.04%        +0.45%        +1.07%        +1.52%        +1.06%
mix4  sphinx3/sphinx3/sphinx3/sphinx3              2.880        +0.21%        +1.69%        +3.67%        +2.01%        +3.50%

Geomean WS gain over no prefetch (mixes complete):
  SRRIP          +0.08%  (6 mixes)
  Mockingjay     +0.55%  (6 mixes)
  util_sampled   +1.17%  (6 mixes)
  ODMR           +1.14%  (6 mixes)
  mj_util        +1.10%  (6 mixes)

Geomean WS gain over SRRIP (mixes complete):
  no prefetch    -0.08%  (6 mixes)
  Mockingjay     +0.47%  (6 mixes)
  util_sampled   +1.09%  (6 mixes)
  ODMR           +1.06%  (6 mixes)
  mj_util        +1.02%  (6 mixes)

Per-core IPC change vs SRRIP (same mix), and useful prefetches per core
mix1:
    core0 sphinx3    srrip IPC 0.2963  Mockingjay  +1.60%  util_sampled  +1.67%  ODMR  +8.58%  mj_util  +1.93%  useful srrip 0  util 18961
    core1 soplex     srrip IPC 0.1768  Mockingjay  +0.60%  util_sampled  +0.27%  ODMR  +0.23%  mj_util  +0.17%  useful srrip 20  util 8650
    core2 mcf        srrip IPC 0.1116  Mockingjay  -0.08%  util_sampled  -0.38%  ODMR  -0.91%  mj_util  -0.37%  useful srrip 87  util 1
    core3 omnetpp    srrip IPC 0.2097  Mockingjay  +0.11%  util_sampled  +0.46%  ODMR  -0.70%  mj_util  +0.44%  useful srrip 0  util 6258
mix6:
    core0 mcf        srrip IPC 0.1384  Mockingjay  +0.44%  util_sampled  -0.55%  ODMR  -0.39%  mj_util  -0.55%  useful srrip 538  util 0
    core1 omnetpp    srrip IPC 0.2497  Mockingjay  -0.00%  util_sampled  +0.32%  ODMR  +0.18%  mj_util  +0.30%  useful srrip 45  util 3851
    core2 xalancbmk  srrip IPC 0.5898  Mockingjay  +0.06%  util_sampled  +0.16%  ODMR  +0.07%  mj_util  +0.21%  useful srrip 5  util 672
    core3 gcc        srrip IPC 1.1473  Mockingjay  -0.01%  util_sampled  +0.13%  ODMR  +0.05%  mj_util  +0.15%  useful srrip 1  util 53
mix3:
    core0 soplex     srrip IPC 0.3314  Mockingjay  +0.61%  util_sampled  +1.26%  ODMR  +3.58%  mj_util  +0.93%  useful srrip 29  util 16577
    core1 mcf        srrip IPC 0.3159  Mockingjay  -0.31%  util_sampled  -0.15%  ODMR  -0.77%  mj_util  -0.27%  useful srrip 8  util 3152
    core2 xalancbmk  srrip IPC 0.6167  Mockingjay  -0.11%  util_sampled  +0.14%  ODMR  -0.09%  mj_util  +0.16%  useful srrip 0  util 1108
    core3 leslie3d   srrip IPC 0.8063  Mockingjay  +0.05%  util_sampled  -0.10%  ODMR  +0.04%  mj_util  -0.18%  useful srrip 0  util 199
mix5:
    core0 soplex     srrip IPC 0.1595  Mockingjay  +0.82%  util_sampled  +2.04%  ODMR  +0.90%  mj_util  +2.10%  useful srrip 9  util 25687
    core1 sphinx3    srrip IPC 0.2794  Mockingjay  +1.24%  util_sampled  +5.97%  ODMR  +7.29%  mj_util  +4.88%  useful srrip 0  util 34390
    core2 mcf        srrip IPC 0.2123  Mockingjay  +0.03%  util_sampled  +0.07%  ODMR  -0.71%  mj_util  +0.19%  useful srrip 12  util 4690
    core3 lbm        srrip IPC 0.5527  Mockingjay  -0.32%  util_sampled  -0.49%  ODMR  -0.43%  mj_util  -0.48%  useful srrip 0  util 0
mix2:
    core0 sphinx3    srrip IPC 0.3060  Mockingjay  +2.02%  util_sampled  +7.59%  ODMR +10.39%  mj_util  +7.56%  useful srrip 0  util 60288
    core1 lbm        srrip IPC 0.6060  Mockingjay  -0.03%  util_sampled  -0.45%  ODMR  -0.52%  mj_util  -0.63%  useful srrip 0  util 0
    core2 gcc        srrip IPC 1.1426  Mockingjay  +0.12%  util_sampled  -0.09%  ODMR  -0.08%  mj_util  +0.05%  useful srrip 1  util 57
    core3 libquantum srrip IPC 0.1418  Mockingjay  +0.25%  util_sampled  -0.58%  ODMR  -0.62%  mj_util  -0.59%  useful srrip 0  util 0
mix4:
    core0 sphinx3    srrip IPC 0.4937  Mockingjay  +2.39%  util_sampled  +3.38%  ODMR  +2.65%  mj_util  +3.22%  useful srrip 0  util 30011
    core1 sphinx3    srrip IPC 0.4955  Mockingjay  +1.72%  util_sampled  +4.30%  ODMR  +1.67%  mj_util  +4.23%  useful srrip 0  util 33669
    core2 sphinx3    srrip IPC 0.4986  Mockingjay  +1.53%  util_sampled  +3.38%  ODMR  +1.50%  mj_util  +3.08%  useful srrip 0  util 30965
    core3 sphinx3    srrip IPC 0.4976  Mockingjay  +0.30%  util_sampled  +2.76%  ODMR  +1.36%  mj_util  +2.63%  useful srrip 0  util 29737

Single-core reference (report, window 0, 4,096 entries, gain over SRRIP): Mockingjay +0.36%, util_sampled +0.38%,
mj_util +0.43%, ODMR +0.45% (42 points), oracle +1.35%. Different window length, so compare only qualitatively.

Caveats: 6 hand-picked mixes (4 contain sphinx3), one window, 50M instructions; differences among util/ODMR/mj_util
(~0.1 point) are within run-to-run noise; no oracle bound in multi-core.
