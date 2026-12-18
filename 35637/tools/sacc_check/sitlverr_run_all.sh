#!/bin/sh
ip link set lo up
# AP_WORKTREE: the experiment worktree, built for SITL
: "${AP_WORKTREE:?set AP_WORKTREE}"
export AP_WORKTREE
T=$(cd "$(dirname "$0")" && pwd)
H=${FORENSIC_DIR:?set FORENSIC_DIR}/sitlverr
for arm in off:0 b4:16 sg:32 sa:64; do
  name=${arm%%:*}; opt=${arm##*:}
  for e in 2 5; do
    d=$H/$name-$e
    [ -f $d/result.txt ] && continue
    timeout 900 python3 $T/gpsverr.py $d $opt $e > $d.out 2>&1
    echo "$name $e rc=$?"
  done
done
