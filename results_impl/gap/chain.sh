#!/bin/bash
# usage: chain.sh <gap trace name, e.g. bfs-10>
# Oracle pipeline for one GAP trace (gap_traces/<name>/<name>.trace.gz), window skip 0, 4,096 entries:
# record the no-prefetch LLC stream (binary tag record; also gives the no-prefetch IPC in gap/nopf),
# emit the oracle future (same options as results_win/unit.sh), then run the oracle in ChampSim.
# The stream is kept in results_impl/gap/streams/ unless it is larger than 2 GB.
set -u
N=$1; B=/Users/lakshsidhu/ACA/Champsim; R=$B/results_impl; G=$R/gap
TP=$B/gap_traces/$N/$N.trace.gz
S=$G/streams/$N.skip0.bin; F=$G/future/$N.skip0.bin
mkdir -p $G/streams $G/future
[ -s $TP ] || { echo "missing trace $TP"; exit 1; }
if [ ! -s $F ]; then
  if [ ! -s $S ]; then
    rm -f $G/nopf/skip0/$N.txt   # a complete nopf output without its stream must be re-recorded
    $R/run.sh gap/nopf record $TP 0 LLC_STREAM_OUT=$S || { rm -f $S; exit 1; }
    grep -q "demand records" $G/nopf/skip0/$N.txt || { echo "record produced no stream summary"; rm -f $S; exit 1; }
  fi
  $B/results_oracle/oracle $S --same-page 0 --lead 200 --pq-delay 300 --emit-future $F.tmp > $G/future/$N.skip0.oracle_replay.txt || { rm -f $F.tmp; exit 1; }
  mv $F.tmp $F
  if [ $(stat -f %z $S) -gt 2147483648 ]; then echo "stream above 2 GB, deleted: $S"; rm -f $S; fi
fi
exec $R/run.sh gap/oracle_s256 triangel_cfg $TP 0 TRIANGEL_POLICY=oracle TRIANGEL_SETS=256 ORACLE_FUTURE=$F
