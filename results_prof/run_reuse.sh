#!/bin/bash
# usage: run_reuse.sh <sets> <trace.champsimtrace.xz> <skip>
# The reuse-based oracle control (policy oracle_reuse: Belady's MIN over all lookups) at <sets> x 16 entries.
# Output: results_prof/sweep_oracle_reuse_s<sets>/skip<K>/<trace>.txt. Needs results_oracle/reuse/<trace>.skip<K>.reuse.bin
# (made by results_oracle/emit_reuse from a recorded stream). Skips runs that are already complete.
S=$1; T=$2; K=$3; B=/Users/lakshsidhu/ACA/Champsim
N=${T%.champsimtrace.xz}
D=$B/results_prof/sweep_oracle_reuse_s$S/skip$K; X=$D/.work_$N
[ -s $D/$N.txt ] && grep -q "LLC Triangel metadata utility" $D/$N.txt && exit 0
mkdir -p $X; cd $X
TRIANGEL_POLICY=oracle_reuse TRIANGEL_SETS=$S ORACLE_REUSE=$B/results_oracle/reuse/$N.skip$K.reuse.bin \
  $B/bin/bimodal-no-no-no-triangel_cfg-lru-1core -warmup_instructions 20000000 -simulation_instructions 100000000 -skip_instructions $K -traces $B/dpc3_traces/$T > $D/$N.txt 2>&1
rm -f triangel_joint_dist.csv; cd ..; rmdir $X 2>/dev/null
exit 0
