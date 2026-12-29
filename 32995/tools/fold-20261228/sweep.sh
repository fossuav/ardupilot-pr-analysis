#!/bin/bash
# Builds of the 2026-12-28 fold (new.lst, positions from 1), one part per worktree:
# sweep.sh PART. From #107 each tree is identical to an old commit's, built on 2026-12-25.
# stm.lst is master and then #5, 8, 10, 60, 67, 92, 103, 106: every binary must match master's.
set -u
F=$(cd "$(dirname "$0")" && pwd); R=$F/results; mkdir -p "$R"
W=/home/andy/github/ardupilot-fold32995$1
[ -d "$W" ] || git -C /home/andy/github/ardupilot-rp2350 worktree add -q --detach "$W" fold/32995-20261228 || exit 1
cd "$W" && git submodule update -q --init --recursive || exit 1
S="python3 $F/../commit_sweep.py --worktree $W -j 5"
N="$S --list $F/new.lst"
M="$S --list $F/stm.lst --consistent"
case $1 in
"") $N --board RPI_UAVFC --from 29 --to 52 --out $R/rp-a.tsv ;;
b)  $N --board RPI_UAVFC --from 53 --to 78 --out $R/rp-b.tsv ;;
c)  $N --board RPI_UAVFC --from 79 --to 106 --out $R/rp-c.tsv ;;
d)  $M --board MatekH743 --only 1,2,3,4,5,6,7,8,9 --out $R/h743.tsv
    $M --board MatekF405 --only 1,8,9 --out $R/f405.tsv
    $M --board CubeOrange --bootloader --only 1,2,9 --out $R/cube-bl.tsv ;;
e)  $N --board RPI_UAVFC --bootloader --only 29,76,94,95,96,106 --out $R/rp-bl.tsv
    $N --board RPI_UAVFC --targets plane --only 69,106 --out $R/plane.tsv
    $N --board RPI_UAVFC --targets rover --only 72,106 --out $R/rover.tsv
    $N --board Pico2 --only 27,75,106 --out $R/pico2.tsv
    $N --board Laurel --only 28,75,106 --out $R/laurel.tsv ;;
esac
echo "PART '$1' DONE"
