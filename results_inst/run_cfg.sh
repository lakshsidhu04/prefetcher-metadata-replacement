#!/bin/bash
# usage: run_cfg.sh <policy: srrip|oracle> <sets> <trace>    (20M warmup, 100M simulated, skip 0)
P=$1; S=$2; T=$3; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_inst/$P/sets$S; W=$D/.work_$N; mkdir -p $W; cd $W
TRIANGEL_POLICY=$P TRIANGEL_SETS=$S ORACLE_FUTURE=$B/results_oracle/future/$N.skip0.bin \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $W 2>/dev/null
