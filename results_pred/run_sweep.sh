#!/bin/bash
# usage: run_sweep.sh <policy> <sets> <shadow_ways> <trace> [skip_instructions]
# Output: results_pred/sweep/<policy>/w<ways>/sets<N>/skip<K>/<trace>.txt (20M warmup, 100M simulated)
P=$1; S=$2; W=$3; T=$4; K=${5:-0}; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_pred/sweep/$P/w$W/sets$S/skip$K; X=$D/.work_$N; mkdir -p $X; cd $X
TRIANGEL_POLICY=$P TRIANGEL_SETS=$S TRIANGEL_SHADOW_WAYS=$W ORACLE_FUTURE=$B/results_oracle/future/$N.skip$K.bin \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
