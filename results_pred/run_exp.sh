#!/bin/bash
# usage: run_exp.sh <tag> <shadow_ways> <shadow_stride> <insert: srrip|brrip> <trace>
# util_sampled at 4,096 entries, skip 0 -> results_pred/exp/<tag>/<trace>.txt
G=$1; W=$2; S=$3; I=$4; T=$5; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_pred/exp/$G; X=$D/.work_$N; mkdir -p $X; cd $X
TRIANGEL_POLICY=${POLICY:-util_sampled} TRIANGEL_SETS=256 TRIANGEL_SHADOW_WAYS=$W TRIANGEL_SHADOW_STRIDE=$S TRIANGEL_INSERT=$I \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
