#!/bin/bash
# usage: run_hk.sh <run.sh arguments...>
# Waits (poll every 30 s, up to 60 min) for the triangel_hk binary built by another agent, then runs run.sh.
H=/Users/lakshsidhu/ACA/Champsim/bin/bimodal-no-no-no-triangel_hk-lru-1core
for i in $(seq 1 120); do [ -x $H ] && break; sleep 30; done
[ -x $H ] || { echo "triangel_hk binary did not appear within 60 min"; exit 1; }
sleep 5   # let a concurrent cp finish
exec /Users/lakshsidhu/ACA/Champsim/results_impl/run.sh "$@"
