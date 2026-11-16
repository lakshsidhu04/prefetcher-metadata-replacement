#!/bin/bash
# usage: run_p5.sh <outdir> <policy> <sets> <degree> <shadow_ways> <insert: srrip|brrip> <trace> <skip>
# Output: results_pred/p5/<outdir>/skip<K>/<trace>.txt (20M warmup, 100M simulated). Skips runs already complete.
O=$1; P=$2; S=$3; G=$4; W=$5; I=$6; T=$7; K=$8; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_pred/p5/$O/skip$K; X=$D/.work_$N
[ -s $D/$N.txt ] && grep -q "LLC Triangel metadata utility" $D/$N.txt && exit 0
mkdir -p $X; cd $X
TRIANGEL_POLICY=$P TRIANGEL_SETS=$S TRIANGEL_DEGREE=$G TRIANGEL_SHADOW_WAYS=$W TRIANGEL_INSERT=$I ORACLE_FUTURE=$B/results_win/future/$N.skip$K.bin \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
