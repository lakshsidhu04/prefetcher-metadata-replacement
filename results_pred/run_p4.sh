#!/bin/bash
# usage: run_p4.sh <outdir> <policy> <sets> <degree> <shadow_ways> <insert: srrip|brrip> <trace>   (skip 0)
# Output: results_pred/p4/<outdir>/<trace>.txt (20M warmup, 100M simulated)
O=$1; P=$2; S=$3; G=$4; W=$5; I=$6; T=$7; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_pred/p4/$O; X=$D/.work_$N; mkdir -p $X; cd $X
TRIANGEL_POLICY=$P TRIANGEL_SETS=$S TRIANGEL_DEGREE=$G TRIANGEL_SHADOW_WAYS=$W TRIANGEL_INSERT=$I \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
