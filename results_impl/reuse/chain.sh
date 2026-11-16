#!/bin/bash
# usage: chain.sh <trace name> <sets>
# Extends the reuse-oracle control (policy oracle_reuse) to a trace whose recorded stream was deleted:
# record the no-prefetch LLC stream (window 0), emit the all-lookups future, then run oracle_reuse.
# Streams are kept in results_oracle/streams/ (also usable by other oracles).
set -u
N=$1; SETS=${2:-256}; B=/Users/lakshsidhu/ACA/Champsim
S=$B/results_oracle/streams/$N.skip0.bin; F=$B/results_oracle/reuse/$N.skip0.reuse.bin
if [ ! -s $F ]; then
  if [ ! -s $S ]; then $B/results_impl/run.sh reuse/record record $N 0 LLC_STREAM_OUT=$S || exit 1; fi
  $B/results_oracle/emit_reuse $S $F || exit 1
fi
exec $B/results_impl/run.sh reuse/oracle_reuse_s$SETS triangel_cfg $N 0 TRIANGEL_POLICY=oracle_reuse TRIANGEL_SETS=$SETS ORACLE_REUSE=$F
