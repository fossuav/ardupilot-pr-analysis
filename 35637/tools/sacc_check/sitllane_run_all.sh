#!/bin/sh
# the lane score prototype (bit 4) in SITL with sitl_sacc_patch.py applied:
# the IMU-fault lane switch at 5 and 10 m/s/s and the 5 m/s hover error
ip link set lo up
: "${AP_WORKTREE:?set AP_WORKTREE}"
export AP_WORKTREE
T=$(cd "$(dirname "$0")/.." && pwd)
H=${FORENSIC_DIR:?set FORENSIC_DIR}
mkdir -p $H/sitllane
for b in 5 10; do
  d=$H/sitllane/imu-sg-$b-r1
  [ -f $d/result.txt ] && continue
  timeout 600 python3 $T/imufault.py $d 16 $b > $d.out 2>&1
  echo "imu $b rc=$?"
done
d=$H/sitllane/verr-sg-5
[ -f $d/result.txt ] || { timeout 900 python3 $T/sacc_check/gpsverr.py $d 16 5 > $d.out 2>&1; echo "verr 5 rc=$?"; }
