# GAP traces (feature tag `gap`), 2026-11-13

## What this is
The problem statement evaluates on SPEC and GAP. Until today the project had only the ten DPC-3
SPEC traces. This adds three real GAP benchmark-suite ChampSim traces (three different kernels:
bfs, cc, pr) and runs the project's metadata-replacement policies on them in the standard
configuration (4,096 entries = TRIANGEL_SETS=256 x 16 ways, degree 1, window skip 0,
20M warmup + 100M simulated, binary `triangel_cfg`). No prefetcher code changed, so there is
no new binary and no regression test (rule 3 does not apply).

## Provenance of the traces
Source: the ML-DPC trace set (ML-Based Data Prefetching Competition, ISCA 2021 ML for
Computer Architecture and Systems workshop, organised by Akanksha Jain and Quang Duong,
UT Austin). Competition page: https://sites.google.com/view/mlarchsys/isca-2021/ml-prefetching-competition
The same folder is the GAP trace link used in the Berti (MICRO 2022) artifact README
(https://github.com/agusnt/Berti-Artifact).
Box share: https://utexas.app.box.com/s/2k54kp8zvrqdfaa8cdhfquvcxwh7yn85
folder ML-DPC/ChampSimTraces/gap (folder id 132804598561; it holds 20 traces:
bc-{0,3,5,12}, bfs-{3,8,10,14}, cc-{5,6,13,14}, pr-{3,5,10,14}, sssp-{3,5,10,14}, .trace.gz).
The ML-DPC/LoadTraces/gap folder holds load-only text traces (`*.txt.xz`) - NOT ChampSim
format, not used.

Each file was downloaded with ranged HTTP requests to
`https://utexas.app.box.com/index.php?rm=box_download_shared_file&shared_name=2k54kp8zvrqdfaa8cdhfquvcxwh7yn85&file_id=<id>`
(redirects to public.boxcloud.com), in 16 MiB chunks, reassembled and size-checked.

| name   | Box file id     | size (bytes) | sha256 | instructions |
|--------|-----------------|-------------:|--------|-------------:|
| bfs-10 | f_782970022735  | 549,827,164  | 3ced82c6a2aed2be01fb00e55ceaad23182328c3ced4d0911c51bc5c8beb25fc | 500,000,001 |
| cc-5   | f_782971699530  | 555,821,282  | 2d424c50cbfba304f6d9232b02e1121e061699fb22187e0ab21fd2e9e7acd4f6 | 500,000,001 |
| pr-3   | f_782970353678  | 737,193,349  | 062d3d85ae8151f93a7bc282b940358fdcf7371ea83177193381b78b68a7db10 | 500,000,001 |

Location: /Users/lakshsidhu/ACA/Champsim/gap_traces/<name>/<name>.trace.gz (1.8 GB in total).
Instruction count = decompressed size (32,000,000,064 bytes for each) / 64. Every trace is
longer than the 120M instructions a run needs, so ChampSim never wraps around.

Graph input: NOT documented. Neither the competition page nor the Box folder says which GAP
input graph (kron/urand/twitter/web/road) or which region the traces come from; the numeric
suffix (-10, -5, -3) is presumably a slice/simpoint index (assumption). Report them as
"GAP bfs/cc/pr, ML-DPC traces, input graph unspecified". The gzip header records the original
file name `bfs-10.trace` with a 2019-09-23 timestamp.

Choice of the three: one trace per kernel for three different kernels (bfs, cc, pr); within a
kernel the slice was picked arbitrarily (there is no information to prefer one). sssp and bc were left out only for the 2 GB
download budget (pr-3 + bfs-10 + cc-5 = 1.84 GB).

## Format checks (done)
- First 2,000,000 records of each file decoded as 64-byte `input_instr` (ip u64, is_branch u8,
  branch_taken u8, dst_regs u8[2], src_regs u8[4], dst_mem u64[2], src_mem u64[4]) with
  python3 -I (scratch script fmtcheck.py): decompressed length a multiple of 64, is_branch
  always 0/1, ~1,400-1,750 distinct user-space ips (0x14..., 0x55... and 0x7ff... ranges),
  plausible heap/stack data addresses, branch fraction 9-20 %, memory-instruction fraction
  19-36 %.
- One short run each (`-warmup_instructions 1000000 -simulation_instructions 4000000`,
  bin/bimodal-no-no-no-triangel_cfg-lru-1core, TRIANGEL_POLICY=srrip TRIANGEL_SETS=256,
  private working directory), all completed (BRANCH_OTHER line present):

| trace  | IPC (5M) | LLC load accesses | metadata hits | prefetches issued |
|--------|---------:|------------------:|--------------:|------------------:|
| bfs-10 | 0.313    | 50,766            | 0             | 0     |
| cc-5   | 0.197    | 149,872           | 3,384 (2.3 %) | 3,384 |
| pr-3   | 0.610    | 68,184            | 0             | 0     |

  So the first 5M instructions of bfs-10 and pr-3 show no temporal metadata hits at all (all
  LLC loads miss; probably a streaming/initialisation phase). Whether the 20M+100M window has
  temporal reuse is unknown until the queued runs finish. Simulation speed: about 9 s per 5M
  instructions alone, so a full 120M run takes roughly 4-8 min under load.

## Pipeline and scripts
- `chain.sh <name>` (modelled on results_impl/reuse/chain.sh): records the no-prefetch LLC
  stream with binary tag `record` (run.sh gap/nopf record <abs trace> 0 LLC_STREAM_OUT=...;
  also gives the no-prefetch IPC in gap/nopf/skip0/<name>.txt), stream kept in gap/streams/
  (deleted only if above 2 GB); emits the oracle future with
  `results_oracle/oracle <stream> --same-page 0 --lead 200 --pq-delay 300 --emit-future gap/future/<name>.skip0.bin`
  (same options as results_win/unit.sh; the offline replay summary goes to
  gap/future/<name>.skip0.oracle_replay.txt); then runs the in-sim oracle:
  run.sh gap/oracle_s256 triangel_cfg <trace> 0 TRIANGEL_POLICY=oracle TRIANGEL_SETS=256 ORACLE_FUTURE=<future>.
  A failed record deletes the partial stream; a complete nopf output without its stream is
  re-recorded; the future is written to .tmp and renamed only on success.
- `run_hk.sh <run.sh args>`: waits (30 s polls, up to 60 min) for
  bin/bimodal-no-no-no-triangel_hk-lru-1core, then runs run.sh. (The binary exists since 11:13.)

## Queued jobs (results_impl/queue/jobs.txt, all appended 11:17-11:21 IST)
Outputs: results_impl/gap/<dir>/skip0/<name>.txt, logs results_impl/queue/logs/<id>.log.

| id | prio | what | output dir | state |
|----|-----:|------|------------|-------|
| gap_oracle_bfs  | 1 | chain: nopf+stream, future, oracle | gap/nopf, gap/oracle_s256 | queued |
| gap_srrip_bfs   | 1 | srrip                           | gap/srrip_s256 | queued |
| gap_util_bfs    | 1 | util_sampled W16 brrip (final predictor) | gap/util_s256 | queued |
| gap_oracle_cc   | 1 | chain                           | gap/nopf, gap/oracle_s256 | queued |
| gap_srrip_cc    | 1 | srrip                           | gap/srrip_s256 | queued |
| gap_util_cc     | 1 | util_sampled W16 brrip          | gap/util_s256 | queued |
| gap_oracle_pr   | 1 | chain                           | gap/nopf, gap/oracle_s256 | queued |
| gap_srrip_pr    | 1 | srrip                           | gap/srrip_s256 | queued |
| gap_util_pr     | 1 | util_sampled W16 brrip          | gap/util_s256 | queued |
| gap_mj_bfs, gap_mj_cc | 1 | mj | gap/mj_s256 | CANCELLED by someone else (cancel.txt, ~11:20) |
| gap_hawkeye_{bfs,cc}, gap_mjutil_{bfs,cc} | 2 | triangel_hk hawkeye / mj_util W16 | gap/hawkeye_s256, gap/mjutil_s256 | CANCELLED by someone else (~11:20) |
| gap_mj_pr, gap_hawkeye_pr, gap_mjutil_pr | 1/2 | as above for pr | | cancelled by me (11:22) to match that pruning |

The cancellations of the mj / hawkeye / mj_util jobs for bfs and cc were appended to
cancel.txt by another agent or the orchestrator while I was queuing (presumably to cut the
queue, ~100 pending jobs on 7 slots). I did not re-queue them; I cancelled the pr
counterparts so that every GAP trace has the same set of policies (nopf, srrip, util, oracle).
To restore them, append the same commands under NEW ids (e.g. gap_mj2_bfs).

## Limitations
- Graph input and trace region unknown (see above); one slice per kernel only, 3 traces.
- 5M-instruction smoke runs show no metadata hits on bfs-10 and pr-3; the GAP results may
  show that the temporal prefetcher (and therefore its replacement policy) barely matters
  on these windows. That would be a result, not a bug - check METADATA_HITS before reading
  IPC differences.
- No Mockingjay (mj) or Hawkeye/mj_util results on GAP because of the cancellations.
- Results were not available when this note was written; nothing about IPC is verified.
