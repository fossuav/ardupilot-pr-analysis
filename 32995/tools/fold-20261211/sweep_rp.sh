#!/bin/bash
# RP2350 build sweep of sq/32995-20261211 in ../ardupilot-sq32995-rp
F=/tmp/claude-1000/s/128267653940/scratchpad/fold
W=/home/andy/github/ardupilot-sq32995-rp
S="python3 /home/andy/github/ardupilot-pr-analysis/32995/tools/commit_sweep.py --worktree $W --list $F/new.lst -j 18"
$S --board RPI_UAVFC --targets copter --from 30 --to 100 --out $F/rp-copter.tsv
$S --board RPI_UAVFC --targets plane --only 30,56,77,87,88,100 --out $F/rp-plane.tsv
$S --board Pico2 --targets copter --only 28,56,58,67,87,88,100 --out $F/pico2.tsv
$S --board Laurel --targets copter --only 29,56,58,63,67,87,88,100 --out $F/laurel.tsv
$S --board RPI_UAVFC --bootloader --from 30 --to 100 --out $F/rp-bl.tsv
$S --board Pico2 --bootloader --only 28,100 --out $F/pico2-bl.tsv
$S --board Laurel --bootloader --only 29,100 --out $F/laurel-bl.tsv
echo SWEEP-RP-DONE
