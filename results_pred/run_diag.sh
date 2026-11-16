#!/bin/bash
# usage: run_diag.sh <shadow_ways> <trace>   (util_sampled, 4,096 entries, skip 0, shadow-vs-oracle diagnostics)
W=$1; T=$2; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_pred/diag/w$W; X=$D/.work_$N; mkdir -p $X; cd $X
TRIANGEL_DIAG=1 TRIANGEL_POLICY=util_sampled TRIANGEL_SETS=256 TRIANGEL_SHADOW_WAYS=$W ORACLE_FUTURE=$B/results_win/future/$N.skip0.bin \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
