#!/bin/bash
# usage: run.sh <outdir> <policy> <sets> <degree> <shadow_ways> <insert: srrip|brrip> <profile: none|out|self|w0> <elacc|-> <trace> <skip>
# Output: results_prof/<outdir>/skip<K>/<trace>.txt (20M warmup, 100M simulated, 1 core, window starts at instruction K).
#   profile=out   a profiling run: also writes results_prof/profile/skip<K>/<trace>.profile (per-PC outcome counters)
#   profile=self  the prof policy with the profile of the same window
#   profile=w0    the prof policy with the profile of window 0 of the same trace (a stale profile)
# Skips runs that are already complete. A prof run waits (up to 2 h) for the profile it needs.
O=$1; P=$2; S=$3; G=$4; W=$5; I=$6; M=$7; E=$8; T=$9; K=${10}; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
R=$B/results_prof; D=$R/$O/skip$K; X=$D/.work_$N
[ -s $D/$N.txt ] && grep -q "LLC Triangel metadata utility" $D/$N.txt && exit 0
mkdir -p $X; cd $X
V=(TRIANGEL_POLICY=$P TRIANGEL_SETS=$S TRIANGEL_DEGREE=$G TRIANGEL_SHADOW_WAYS=$W TRIANGEL_INSERT=$I ORACLE_FUTURE=$B/results_win/future/$N.skip$K.bin)
PF=
case $M in
  out)  mkdir -p $R/profile/skip$K; V+=(TRIANGEL_PROFILE_OUT=$R/profile/skip$K/$N.profile.tmp) ;;
  self) PF=$R/profile/skip$K/$N.profile ;;
  w0)   PF=$R/profile/skip0/$N.profile ;;
esac
if [ -n "$PF" ]; then
  for i in $(seq 1 720); do [ -s $PF ] && break; sleep 10; done
  [ -s $PF ] || { echo "no profile $PF" > $D/$N.txt; exit 1; }
  V+=(TRIANGEL_PROFILE=$PF)
fi
[ "$E" != "-" ] && V+=(TRIANGEL_PROF_ELACC=$E)
env "${V[@]}" $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
[ "$M" = out ] && [ -s $R/profile/skip$K/$N.profile.tmp ] && mv $R/profile/skip$K/$N.profile.tmp $R/profile/skip$K/$N.profile
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
exit 0
