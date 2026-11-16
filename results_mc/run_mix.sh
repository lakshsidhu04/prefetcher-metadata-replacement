#!/bin/bash
# usage: run_mix.sh <mix id> <config>    4-core run of one mix (results_mc/mixes.txt) under one LLC-prefetcher config.
# configs: nopf srrip mj util odmr mj_util. Table: TRIANGEL_SETS=1024 (16,384 entries = 4,096 per core).
# Window: SIM_WARMUP / SIM_INSTR per core (default 10M / 50M). Output: results_mc/<config>/<mix>.txt; complete runs are skipped.
set -u
M=$1; C=$2; B=/Users/lakshsidhu/ACA/Champsim; R=$B/results_mc
read -r _ T0 T1 T2 T3 <<< "$(grep "^$M " $R/mixes.txt)"
[ -n "${T3:-}" ] || { echo "unknown mix $M"; exit 1; }
TR=""; for t in $T0 $T1 $T2 $T3; do TR="$TR $B/dpc3_traces/$t.champsimtrace.xz"; done
D=$R/$C; OUT=$D/$M.txt; X=$D/.work_$M; mkdir -p $X
if [ -s $OUT ] && grep -q BRANCH_OTHER $OUT; then echo "already complete: $OUT"; exit 0; fi
P=triangel_cfg; E="TRIANGEL_SETS=1024"
case $C in
  nopf)    P=no ;;
  srrip)   E="$E TRIANGEL_POLICY=srrip" ;;
  mj)      E="$E TRIANGEL_POLICY=mj" ;;
  util)    E="$E TRIANGEL_POLICY=util_sampled TRIANGEL_SHADOW_WAYS=16 TRIANGEL_INSERT=brrip" ;;
  odmr)    P=triangel_odmr; E="$E TRIANGEL_POLICY=odmr" ;;
  mj_util) P=triangel_hk; E="$E TRIANGEL_POLICY=mj_util TRIANGEL_SHADOW_WAYS=16" ;;
  *) echo "unknown config $C"; exit 1 ;;
esac
cd $X
s=$(date +%s)
env $E $B/bin/bimodal-no-no-no-$P-lru-4core -warmup_instructions ${SIM_WARMUP:-10000000} \
  -simulation_instructions ${SIM_INSTR:-50000000} -traces $TR > $OUT.tmp 2>&1
rc=$?; mv $OUT.tmp $OUT; rm -f triangel_joint_dist.csv; cd $D; rmdir $X 2>/dev/null
echo "$(date +%H:%M:%S) $M $C exit $rc $(( $(date +%s) - s ))s" >> $R/progress.log
grep -q BRANCH_OTHER $OUT || { echo "INCOMPLETE: $OUT"; exit 1; }
