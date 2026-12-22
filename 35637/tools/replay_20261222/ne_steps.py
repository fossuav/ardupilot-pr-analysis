#!/usr/bin/env python3
"""XKF1 horizontal position steps for one core: consecutive samples whose
position moved over a limit more than their velocity explains.

usage: ne_steps.py LOG CORE [LIMIT_M]
"""
import math
import sys
from pymavlink import mavutil

path, core = sys.argv[1], int(sys.argv[2])
lim = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
m = mavutil.mavlink_connection(path)
prev = None
while True:
    r = m.recv_match(type='XKF1')
    if r is None:
        break
    if r.C != core:
        continue
    t = r.TimeUS * 1e-6
    if prev:
        dt = t - prev[0]
        sn = (r.PN - prev[1]) - 0.5 * (r.VN + prev[3]) * dt
        se = (r.PE - prev[2]) - 0.5 * (r.VE + prev[4]) * dt
        if math.hypot(sn, se) > lim and dt < 0.5:
            print(f'raw {t:8.2f}  position step N {sn:+.2f} E {se:+.2f} m')
    prev = (t, r.PN, r.PE, r.VN, r.VE)
