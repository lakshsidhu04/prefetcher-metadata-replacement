#!/bin/bash
# usage: run.sh <outdir> <llc_pref tag> <trace> <skip> [VAR=VALUE ...]
#   outdir   relative to results_impl/ (for example hk/hawkeye_s256)
#   tag      the binary is bin/bimodal-no-no-no-<tag>-lru-1core (triangel_cfg, triangel_hk, record, ...)
#   trace    a name in dpc3_traces/ (with or without .champsimtrace.xz) or an absolute path (.xz or .gz)
#   VAR=VALUE  environment for the simulator (TRIANGEL_POLICY=..., ORACLE_FUTURE=/abs/path, ...)
# Run length: SIM_WARMUP (default 20000000) and SIM_INSTR (default 100000000) from the caller's environment.
# Output: results_impl/<outdir>/skip<K>/<name>.txt. A run whose output is complete (ends with the
# BRANCH_OTHER line) is skipped, so re-queuing is safe. Exit status 1 if the run did not complete.
set -u
O=$1; BT=$2; T=$3; K=$4; shift 4
B=/Users/lakshsidhu/ACA/Champsim; R=$B/results_impl
case $T in
  /*) TP=$T ;;
  *)  TP=$B/dpc3_traces/${T%.champsimtrace.xz}.champsimtrace.xz ;;
esac
N=$(basename "$TP"); N=${N%.xz}; N=${N%.gz}; N=${N%.champsimtrace}; N=${N%.trace}
D=$R/$O/skip$K; X=$D/.work_$N; OUT=$D/$N.txt
if [ -s "$OUT" ] && grep -q BRANCH_OTHER "$OUT"; then echo "already complete: $OUT"; exit 0; fi
[ -x $B/bin/bimodal-no-no-no-$BT-lru-1core ] || { echo "no binary for $BT"; exit 1; }
mkdir -p "$X"; cd "$X" || exit 1
env "$@" $B/bin/bimodal-no-no-no-$BT-lru-1core -warmup_instructions ${SIM_WARMUP:-20000000} \
  -simulation_instructions ${SIM_INSTR:-100000000} -skip_instructions $K -traces "$TP" > "$OUT.tmp" 2>&1
rc=$?
mv "$OUT.tmp" "$OUT"
rm -f triangel_joint_dist.csv; cd "$D"; rmdir "$X" 2>/dev/null
if ! grep -q BRANCH_OTHER "$OUT"; then echo "INCOMPLETE (exit $rc): $OUT"; exit 1; fi
echo "complete: $OUT"
