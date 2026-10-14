#!/bin/bash
T=$1; B=/Users/lakshsidhu/ACA/Champsim
/Users/lakshsidhu/ACA/Champsim/bin/bimodal-no-no-no-no-lru-1core -warmup_instructions 10000000 -simulation_instructions 50000000 -traces $B/dpc3_traces/$T > $T.txt 2>&1
