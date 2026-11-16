#!/bin/bash
# usage: unit.sh <trace.champsimtrace.xz> <skip_instructions>
# One (trace, window): record the no-prefetch stream (also gives the no-prefetch IPC),
# emit the oracle's future, replay offline, delete the stream, then run SRRIP,
# Mockingjay and the oracle in ChampSim at 4,096 entries. 20M warmup, 100M simulated.
T=$1; K=$2; B=/Users/lakshsidhu/ACA/Champsim; R=$B/results_win
N=${T%.champsimtrace.xz}; ID=$N.skip$K
S=$R/stream_tmp/$ID.bin; F=$R/future/$ID.bin
SIM="-warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T"
mkdir -p $R/{nopf,srrip,mockingjay,oracle,replay}/skip$K
log() { echo "$(date +%H:%M:%S) $ID $*" >> $R/logs/progress.log; }

# 1. record (no-prefetch run)
if [ ! -s $R/nopf/skip$K/$N.txt ] || ! grep -q "demand records" $R/nopf/skip$K/$N.txt; then
  W=$R/stream_tmp/.w_$ID; mkdir -p $W; cd $W
  LLC_STREAM_OUT=$S $B/bin/bimodal-no-no-no-record-lru-1core $SIM > $R/nopf/skip$K/$N.txt 2>&1
  cd $R; rm -rf $W
fi
if ! grep -q "demand records" $R/nopf/skip$K/$N.txt; then log "record failed or trace too short"; rm -f $S; exit 0; fi
log "recorded"

# 2. future + offline replay (needs the stream)
if [ -s $S ]; then
  $R/../results_oracle/oracle $S --same-page 0 --lead 200 --pq-delay 300 --emit-future $F > /dev/null
  for p in srrip oracle; do
    $R/../results_oracle/oracle $S --policy $p --same-page 0 --lead 200 --pq-delay 300 > $R/replay/skip$K/$N.$p.txt
  done
  rm -f $S
  log "future+replay done"
fi
[ -s $F ] || { log "no future"; exit 0; }

# 3. simulator runs
run() { # policy sets binary-config
  P=$1; D=$R/$P/skip$K; W=$D/.work_$N
  [ -s $D/$N.txt ] && grep -q "LLC Triangel metadata utility" $D/$N.txt && return
  mkdir -p $W; cd $W
  if [ "$P" = mockingjay ]; then
    $B/bin/bimodal-no-no-no-triangel-lru-1core $SIM > $D/$N.txt 2>&1
  else
    TRIANGEL_POLICY=$P TRIANGEL_SETS=256 ORACLE_FUTURE=$F $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core $SIM > $D/$N.txt 2>&1
  fi
  rm -f triangel_joint_dist.csv; cd $R; rmdir $W 2>/dev/null
  log "$P done"
}
run srrip; run oracle; run mockingjay
log "unit complete"
