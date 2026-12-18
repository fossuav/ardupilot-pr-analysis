#!/bin/sh
ip link set lo up
# AP_WORKTREE: the experiment worktree, built for SITL
: "${AP_WORKTREE:?set AP_WORKTREE}"
export AP_WORKTREE
T=$(cd "$(dirname "$0")/.." && pwd)
H=${FORENSIC_DIR:?set FORENSIC_DIR}/sitlfault
for arm in off:0 b4:16 sg:32 sa:64; do
  name=${arm%%:*}; opt=${arm##*:}
  for b in 2 5 10 20; do
    d=$H/$name-$b
    [ -f $d/result.txt ] && continue
    timeout 600 python3 $T/imufault.py $d $opt $b > $d.out 2>&1
    echo "$name $b rc=$?"
  done
done
