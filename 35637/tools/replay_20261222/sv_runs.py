#!/usr/bin/env python3
"""Runs of XKF4.SV at or over a threshold for one core, with their start, length and peak.

usage: sv_runs.py LOG CORE THRESH [T0 T1]
Times are raw TimeUS seconds, and also seconds from the log's first message.
"""
import sys
from pymavlink import mavutil

path, core, th = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
t0w, t1w = (float(sys.argv[4]), float(sys.argv[5])) if len(sys.argv) > 5 else (0, 1e12)
m = mavutil.mavlink_connection(path)
first = None
run = None
while True:
    r = m.recv_match(type='XKF4')
    if r is None:
        break
    t = r.TimeUS * 1e-6
    if first is None:
        first = t
    if r.C != core or not (t0w <= t <= t1w):
        continue
    if r.SV >= th:
        if run is None:
            run = [t, t, r.SV]
        run[1] = t
        run[2] = max(run[2], r.SV)
    elif run is not None:
        print(f'raw {run[0]:8.2f}  (log {run[0]-first:7.2f})  over {th} for {run[1]-run[0]+0.1:4.1f} s  peak {run[2]:.2f}')
        run = None
if run:
    print(f'raw {run[0]:8.2f}  (log {run[0]-first:7.2f})  over {th} for {run[1]-run[0]+0.1:4.1f} s  peak {run[2]:.2f}')
