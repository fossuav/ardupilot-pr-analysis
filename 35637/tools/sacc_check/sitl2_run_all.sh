#!/bin/sh
# SITL with NAV-PVT's speed accuracy in mm/s and a 0.2 m/s floor (sitl_sacc_patch.py)
ip link set lo up
# AP_WORKTREE: the experiment worktree, built for SITL
: "${AP_WORKTREE:?set AP_WORKTREE}"
export AP_WORKTREE
T=$(cd "$(dirname "$0")/.." && pwd)
H=${FORENSIC_DIR:?set FORENSIC_DIR}
for r in r1 r2; do
  for arm in off:0 sg:32; do
    name=${arm%%:*}; opt=${arm##*:}
    for b in 2 5 10 20; do
      d=$H/sitl2/imu-$name-$b-$r
      [ -f $d/result.txt ] && continue
      timeout 600 python3 $T/imufault.py $d $opt $b > $d.out 2>&1
      echo "imu $name $b $r rc=$?"
    done
  done
done
for arm in off:0 sg:32 sa:64; do
  name=${arm%%:*}; opt=${arm##*:}
  for e in 2 5; do
    d=$H/sitl2/verr-$name-$e
    [ -f $d/result.txt ] && continue
    timeout 900 python3 $T/sacc_check/gpsverr.py $d $opt $e > $d.out 2>&1
    echo "verr $name $e rc=$?"
  done
done
