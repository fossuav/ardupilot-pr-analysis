#!/usr/bin/env python3
"""Print the tune-relevant parameters each log flew, and the param files beside them."""
import re
import sys

from pymavlink import mavutil

PAT = re.compile(r"^(RLL_RATE|PTCH_RATE|YAW_RATE|RLL2SRV|PTCH2SRV|YAW2SRV|MIXING|SERVO[1-8]_(MIN|MAX|TRIM|REVERSED|FUNCTION)|TRIM_|PTCH_TRIM|ROLL_LIMIT|PTCH_LIM|LIM_|TECS_|THR_|KFF_|AHRS_TRIM|SCHED_LOOP|INS_GYRO_FILTER|INS_HNTCH_ENABLE|AIRSPEED_|ARSPD_USE|ARSPD_TYPE|STALL|NAVL1|TKOFF_|FLIGHT_OPTIONS|ONESHOT|AUTOTUNE|LOG_BITMASK|ACRO_)")


def from_log(path):
    m = mavutil.mavlink_connection(path)
    p = {}
    while True:
        msg = m.recv_match(type="PARM")
        if msg is None:
            break
        p[msg.Name] = msg.Value
    return p


def from_file(path):
    p = {}
    for line in open(path):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"[,\s]+", line)
        if len(parts) >= 2:
            try:
                p[parts[0]] = float(parts[1])
            except ValueError:
                pass
    return p


srcs = [(a, from_log(a) if a.endswith(".bin") else from_file(a)) for a in sys.argv[1:]]
names = sorted({k for _, p in srcs for k in p if PAT.match(k)})
print("param".ljust(22) + "".join(s[0][:14].rjust(15) for s in srcs))
for k in names:
    vals = [p.get(k) for _, p in srcs]
    if len({v for v in vals}) == 1 and "--all" not in sys.argv:
        pass
    print(k.ljust(22) + "".join(("-" if v is None else f"{v:.6g}").rjust(15) for v in vals))
