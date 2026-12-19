#!/bin/sh
# sitl2_run_all.sh's gated arm again with GPS_HIGH_G_LAG_S at 1.2 s in the
# experiment tree (sitl_sacc_patch.py applied); off is the same tree's as before
ip link set lo up
: "${AP_WORKTREE:?set AP_WORKTREE}"
export AP_WORKTREE
T=$(cd "$(dirname "$0")/.." && pwd)
H=${FORENSIC_DIR:?set FORENSIC_DIR}
mkdir -p $H/sitl12
for r in r1 r2; do
  for b in 2 5 10 20; do
    d=$H/sitl12/imu-sg-$b-$r
    [ -f $d/result.txt ] && continue
    timeout 600 python3 $T/imufault.py $d 32 $b > $d.out 2>&1
    echo "imu sg $b $r rc=$?"
  done
done
for e in 2 5; do
  d=$H/sitl12/verr-sg-$e
  [ -f $d/result.txt ] && continue
  timeout 900 python3 $T/sacc_check/gpsverr.py $d 32 $e > $d.out 2>&1
  echo "verr sg $e rc=$?"
done
