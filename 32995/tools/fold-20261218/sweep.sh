#!/bin/bash
# Build sweep of fold/32995-20261218 (new.lst, positions from 1) in its own worktree.
# STM32 first: the six targets of #1's message on master's tree at master's ChibiOS
# and at the folded pin, then MatekH743 Copter at #1, #9, #13 and #24 as on 2026-12-11.
# Then RP2350: RPI_UAVFC Copter and bootloader from #30, Plane, Pico2 and Laurel at
# their first commit, where their own files change, and the head.
set -u
T=/home/andy/github/ardupilot-pr-analysis/32995/tools
F=$T/fold-20261218
R=$F/results
W=/home/andy/github/ardupilot-fold32995
mkdir -p $R
S="python3 $T/commit_sweep.py --worktree $W --list $F/new.lst"

cd $W || exit 1
git checkout -q --detach b8362e4470 && git submodule update -q --init --recursive || exit 1
# the folded pin is on no ArduPilot/ChibiOS branch; take it from the main checkout's
# ChibiOS, whose HEAD (alpha3's pin, #115 on 6809535eb3) descends from it
git -C modules/ChibiOS fetch -q /home/andy/github/ardupilot-rp2350/modules/ChibiOS HEAD || exit 1
for rev in 9aebaf4a40442277d01bd9dd38c13713fc45ef41 6809535eb3c224148bf74aad9820342c1fc09598; do
  git -C modules/ChibiOS checkout -q $rev || exit 1
  for spec in MatekH743:copter MatekF405:copter MatekF765-Wing:plane MatekG474-Periph:AP_Periph MatekL431-Periph:AP_Periph CubeOrange:bootloader; do
    b=${spec%%:*}; t=${spec##*:}
    if [ $t = bootloader ]; then
      ./waf configure --board $b --bootloader --consistent-builds --no-submodule-update > $R/st_cfg.log 2>&1 && ./waf -j 12 bootloader > $R/st_${b}_${t}_${rev:0:9}.log 2>&1
      rc=$?; f=build/$b/bin/AP_Bootloader.bin
    else
      ./waf configure --board $b --consistent-builds --no-submodule-update > $R/st_cfg.log 2>&1 && ./waf -j 12 $t > $R/st_${b}_${t}_${rev:0:9}.log 2>&1
      rc=$?; f=$(ls build/$b/bin/*.bin | grep -v _with_bl | head -1)
    fi
    echo "${rev:0:9} $b $t exit=$rc $(sha256sum $f | cut -c1-16) $f" >> $R/st_results.txt
  done
done
$S -j 12 --board MatekH743 --targets copter --consistent --only 1,9,13,24 --out $R/h743.tsv

$S -j 14 --board RPI_UAVFC --targets copter --from 30 --to 99 --out $R/rp-copter.tsv
$S -j 14 --board RPI_UAVFC --bootloader --from 30 --to 99 --out $R/rp-bl.tsv
$S -j 14 --board RPI_UAVFC --targets plane --only 30,99 --out $R/rp-plane.tsv
$S -j 14 --board Pico2 --targets copter --only 28,55,57,66,81,94,96,99 --out $R/pico2.tsv
$S -j 14 --board Laurel --targets copter --only 29,55,57,62,66,81,96,99 --out $R/laurel.tsv
$S -j 14 --board Pico2 --bootloader --only 28,99 --out $R/pico2-bl.tsv
$S -j 14 --board Laurel --bootloader --only 29,99 --out $R/laurel-bl.tsv
echo SWEEP-DONE
