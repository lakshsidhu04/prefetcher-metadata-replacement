#!/bin/bash
# usage: run.sh <config> <trace>
C=$1; T=$2; B=/Users/lakshsidhu/ACA/Champsim
D=$B/results_mj_vs_srrip/$C; mkdir -p $D/$T; cd $D/$T
$B/bin/bimodal-no-no-no-$C-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > ../$T.txt 2>&1
