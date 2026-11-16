#!/bin/bash
# Queue summary: total, started, finished, failed, running, pending (by priority).
Q=/Users/lakshsidhu/ACA/Champsim/results_impl/queue
total=$(grep -v '^#' $Q/jobs.txt 2>/dev/null | grep -c $'\t')
st=$(wc -l < $Q/started.txt 2>/dev/null || echo 0)
fin=$(wc -l < $Q/finished.txt 2>/dev/null || echo 0)
fail=$(awk -F'\t' '$2!=0' $Q/finished.txt 2>/dev/null | wc -l)
echo "$(date +%H:%M:%S) jobs=$total started=$st finished=$fin failed=$fail running=$((st-fin)) pending=$((total-st))"
[ "$fail" -gt 0 ] && awk -F'\t' '$2!=0 {print "  FAILED", $1, "exit", $2}' $Q/finished.txt
pgrep -f results_impl/queue/runner.py > /dev/null && echo "runner: alive" || echo "runner: NOT RUNNING"
