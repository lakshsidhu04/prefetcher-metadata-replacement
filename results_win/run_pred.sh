#!/bin/bash
# usage: run_pred.sh <trace.champsimtrace.xz> <skip_instructions> <shadow_ways>
# util_sampled at 4,096 entries for one (trace, window); output results_win/util_sampled_w<ways>/skip<K>/<trace>.txt
T=$1; K=$2; W=$3; B=/Users/lakshsidhu/ACA/Champsim; R=$B/results_win
N=${T%.champsimtrace.xz}; D=$R/util_sampled_w$W/skip$K; X=$D/.work_$N
[ -s $D/$N.txt ] && grep -q "LLC Triangel metadata utility" $D/$N.txt && exit 0
mkdir -p $X; cd $X
TRIANGEL_POLICY=util_sampled TRIANGEL_SETS=256 TRIANGEL_SHADOW_WAYS=$W \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd $R; rmdir $X 2>/dev/null
