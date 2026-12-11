#!/bin/bash
# STM32: six targets on master's tree with master's ChibiOS and the new pin (= new #1),
# then MatekH743 Copter at the other commits that changed shared code.
F=/tmp/claude-1000/s/128267653940/scratchpad/fold
W=/home/andy/github/ardupilot-sq32995-st
O=$F/st; mkdir -p $O
cd $W
for rev in 9aebaf4a4 950c2395b; do
  git -C modules/ChibiOS checkout -q $rev || exit 1
  for spec in MatekH743:copter MatekF405:copter MatekF765-Wing:plane MatekG474-Periph:AP_Periph MatekL431-Periph:AP_Periph CubeOrange:bootloader; do
    b=${spec%%:*}; t=${spec##*:}
    if [ $t = bootloader ]; then
      ./waf configure --board $b --bootloader --consistent-builds --no-submodule-update > $O/cfg.log 2>&1 && ./waf -j 6 bootloader > $O/${b}_${t}_$rev.log 2>&1
      f=build/$b/bin/AP_Bootloader.bin
    else
      ./waf configure --board $b --consistent-builds --no-submodule-update > $O/cfg.log 2>&1 && ./waf -j 6 $t > $O/${b}_${t}_$rev.log 2>&1
      f=$(ls build/$b/bin/*.bin | grep -v _with_bl | head -1)
    fi
    echo "$rev $b $t exit=$? $(sha256sum $f | cut -c1-16) $f" >> $O/results.txt
  done
done
python3 /home/andy/github/ardupilot-pr-analysis/32995/tools/commit_sweep.py --worktree $W --list $F/new.lst -j 6 \
  --board MatekH743 --targets copter --consistent --only 1,9,13,24 --out $F/h743.tsv
echo SWEEP-ST-DONE
