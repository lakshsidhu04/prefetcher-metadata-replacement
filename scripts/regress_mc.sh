#!/bin/bash
# Single-core regression: pre-patch binaries (bin_pre_multicore) vs patched 1-core binaries must print identical output.
B=/Users/lakshsidhu/ACA/Champsim; O=$B/results_mc/regress; mkdir -p $O
one() { # tag trace binary env...
  local tag=$1 tr=$2 bin=$3; shift 3
  for ver in old new; do
    local exe=$B/bin/$bin; [ $ver = old ] && exe=$B/bin_pre_multicore/$bin
    local w=$O/.w_${tag}_${tr}_$ver; mkdir -p $w; cd $w
    env "$@" $exe -warmup_instructions 2000000 -simulation_instructions 10000000 -traces $B/dpc3_traces/$tr.champsimtrace.xz > $O/${tag}_${tr}_$ver.txt 2>&1
    cd $O; rm -rf $w
  done
  if diff <(grep -v -i "time\|heartbeat" $O/${tag}_${tr}_old.txt) <(grep -v -i "time\|heartbeat" $O/${tag}_${tr}_new.txt) > /dev/null; then
    echo "IDENTICAL $tag $tr ($(grep -c . $O/${tag}_${tr}_new.txt) lines, $(grep 'CPU 0 cumulative IPC' $O/${tag}_${tr}_new.txt | tail -1 | awk '{print $5}'))"
  else echo "DIFFERS $tag $tr"; fi
}
C=bimodal-no-no-no-triangel_cfg-lru-1core; D=bimodal-no-no-no-triangel_odmr-lru-1core; H=bimodal-no-no-no-triangel_hk-lru-1core
for tr in 482.sphinx3-1522B 605.mcf_s-1644B; do
  one srrip $tr $C TRIANGEL_POLICY=srrip &
  one mj $tr $C TRIANGEL_POLICY=mj &
  one util16 $tr $C TRIANGEL_POLICY=util_sampled TRIANGEL_SHADOW_WAYS=16 &
  one oracle $tr $C TRIANGEL_POLICY=oracle ORACLE_FUTURE=$B/results_win/future/$tr.skip0.bin &
  one odmr $tr $D TRIANGEL_POLICY=odmr &
  one hawkeye $tr $H TRIANGEL_POLICY=hawkeye &
  one mj_util $tr $H TRIANGEL_POLICY=mj_util &
  wait
done
