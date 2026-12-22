#!/usr/bin/env python3
"""XKF1 height steps for one core: consecutive samples whose PD moved over a
limit more than their VD explains.

usage: pd_steps.py LOG CORE [LIMIT_M]
"""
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
        step = (r.PD - prev[1]) - 0.5 * (r.VD + prev[2]) * dt
        if abs(step) > lim and dt < 0.5:
            print(f'raw {t:8.2f}  height step {-step:+.2f} m')
    prev = (t, r.PD, r.VD)
