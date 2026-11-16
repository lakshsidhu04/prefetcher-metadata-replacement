#!/bin/bash
# Sequential builds for the multi-core patch (build_champsim.sh edits inc/champsim.h, so no parallel builds).
cd /Users/lakshsidhu/ACA/Champsim
set -e
for spec in "triangel_cfg 1" "triangel_odmr 1" "triangel_hk 1" "no 4" "triangel_cfg 4" "triangel_odmr 4" "triangel_hk 4"; do
  set -- $spec
  echo "=== building $1 $2-core"
  ./build_champsim.sh bimodal no no no "$1" lru "$2" > "scripts/.build_$1_$2.log" 2>&1 || { echo "FAILED $1 $2"; tail -30 "scripts/.build_$1_$2.log"; exit 1; }
  grep -i " error\|warning: unused" "scripts/.build_$1_$2.log" | head -5 || true
done
grep -n "define NUM_CPUS" inc/champsim.h
echo ALL BUILT
