#!/bin/bash
# usage: run_window.sh <config> <trace> <skip_instructions>   (config: triangel_srrip | triangel)
C=$1; T=$2; K=$3; B=/Users/lakshsidhu/ACA/Champsim
P=srrip; [ "$C" = triangel ] && P=mockingjay
N=${T%.champsimtrace.xz}
D=$B/results_mj_vs_srrip/runs/$P/skip$K; W=$D/.work_$N; mkdir -p $W; cd $W
$B/bin/bimodal-no-no-no-$C-lru-1core -skip_instructions $K -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
mv triangel_joint_dist.csv $D/$N.csv; cd ..; rmdir $W
