#!/bin/bash
# usage: sweep.sh <trace-basename> <policy> <sets>   -> sweep/<trace>.<policy>.<sets>.txt
cd /Users/lakshsidhu/ACA/Champsim/results_oracle
./oracle streams/$1.skip0.bin --policy $2 --sets $3 --same-page 0 --lead 200 --pq-delay 300 > sweep/$1.$2.$3.txt
