#!/bin/bash
set -eu
B=/Users/lakshsidhu/ACA/Champsim; R=$B/results_impl/run.sh; J=$B/results_impl/queue/jobs.txt
SN=(mcf1644 sphinx3 soplex leslie3d omnetpp)
TR=(605.mcf_s-1644B 482.sphinx3-1522B 450.soplex-92B 437.leslie3d-273B 620.omnetpp_s-874B)
out=""
for i in 0 1 2 3 4; do t=${TR[$i]}; s=${SN[$i]}
  out+=$(printf '1\tflt_srrip_%s\t%s flt/srrip_s256 triangel_flt %s 0 TRIANGEL_FILTER=1 TRIANGEL_POLICY=srrip TRIANGEL_SETS=256' "$s" "$R" "$t")$'\n'
  out+=$(printf '1\tflt_util_%s\t%s flt/util_s256 triangel_flt %s 0 TRIANGEL_FILTER=1 TRIANGEL_POLICY=util_sampled TRIANGEL_SHADOW_WAYS=16 TRIANGEL_INSERT=brrip TRIANGEL_SETS=256' "$s" "$R" "$t")$'\n'
done
for i in 0 1 2 3 4; do t=${TR[$i]}; s=${SN[$i]}
  out+=$(printf '2\tflt_mj_%s\t%s flt/mj_s256 triangel_flt %s 0 TRIANGEL_FILTER=1 TRIANGEL_POLICY=mj TRIANGEL_SETS=256' "$s" "$R" "$t")$'\n'
  out+=$(printf '2\tflt_oracle_%s\t%s flt/oracle_s256 triangel_flt %s 0 TRIANGEL_FILTER=1 TRIANGEL_POLICY=oracle TRIANGEL_SETS=256 ORACLE_FUTURE=%s/results_win/future/%s.skip0.bin' "$s" "$R" "$t" "$B" "$t")$'\n'
done
if [ "${1:-}" = go ]; then printf '%s' "$out" >> $J; else printf '%s' "$out"; fi
