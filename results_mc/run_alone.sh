#!/bin/bash
# usage: run_alone.sh <trace>   single-core no-prefetch IPC_alone for weighted speedup (same window as run_mix.sh).
set -u
T=$1; B=/Users/lakshsidhu/ACA/Champsim; D=$B/results_mc/alone; mkdir -p $D
[ -s $D/$T.txt ] && grep -q BRANCH_OTHER $D/$T.txt && exit 0
$B/bin/bimodal-no-no-no-no-lru-1core -warmup_instructions ${SIM_WARMUP:-10000000} -simulation_instructions ${SIM_INSTR:-50000000} \
  -traces $B/dpc3_traces/$T.champsimtrace.xz > $D/$T.txt 2>&1
echo "$(date +%H:%M:%S) alone $T exit $?" >> $B/results_mc/progress.log
