#!/bin/bash
# usage: record.sh <trace> <skip_instructions>
# Records the no-prefetch LLC demand stream for one trace window.
T=$1; K=${2:-0}; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_oracle/streams; mkdir -p $D
LLC_STREAM_OUT=$D/$N.skip$K.bin $B/bin/bimodal-no-no-no-record-lru-1core -skip_instructions $K -warmup_instructions 20000000 -simulation_instructions 100000000 -traces $B/dpc3_traces/$T > $D/$N.skip$K.txt 2>&1
