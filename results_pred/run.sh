#!/bin/bash
# usage: run.sh <policy: util|util_nobypass|util_oracle|srrip> <sets> <trace> [skip_instructions]
# Output: results_pred/<policy>/sets<N>/skip<K>/<trace>.txt (20M warmup, 100M simulated)
P=$1; S=$2; T=$3; K=${4:-0}; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_pred/$P/sets$S/skip$K; W=$D/.work_$N; mkdir -p $W; cd $W
TRIANGEL_POLICY=$P TRIANGEL_SETS=$S ORACLE_FUTURE=$B/results_oracle/future/$N.skip$K.bin \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $W 2>/dev/null
