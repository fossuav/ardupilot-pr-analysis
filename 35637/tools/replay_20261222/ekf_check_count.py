#!/usr/bin/env python3
"""Highest fail count Copter's EKF check would reach on the logged ratios.

Models ekf_check() and ekf_over_threshold() at SFD 21238bbc: XKF4.SV and SP
through a 5 Hz low pass (FS_EKF_FILT) at 10 Hz, SM unfiltered, the optical
flow taken as healthy, the count up one a failed check and down one a passed
check. The failsafe trips at 10. The check's phase against the log is not
known, so five are tried. It takes a position as always available.

Usage: ekf_check_count.py LOG CORE START END [THRESH]
Times are TimeUS in seconds. A Replay's re-run cores are CORE + 100.
"""
import math
import sys

import numpy as np
from pymavlink import mavutil

log, core = sys.argv[1], int(sys.argv[2])
start, end = float(sys.argv[3]), float(sys.argv[4])
thresh = float(sys.argv[5]) if len(sys.argv) > 5 else 1.1

rows = []
m = mavutil.mavlink_connection(log)
while True:
    msg = m.recv_match(type='XKF4')
    if msg is None:
        break
    t = msg.TimeUS * 1e-6
    if msg.C == core and start < t < end:
        rows.append((t, msg.SV, msg.SP, msg.SM))
rows = np.array(rows)
alpha = 0.1 / (0.1 + 1 / (2 * math.pi * 5))

print("rows %u, SV >= 1: %u (peak %.2f), SP >= 1: %u (peak %.2f)" % (
    len(rows), (rows[:, 1] >= 1).sum(), rows[:, 1].max(),
    (rows[:, 2] >= 1).sum(), rows[:, 2].max()))
for phase in (0, 0.02, 0.04, 0.06, 0.08):
    times = np.arange(start + phase, end, 0.1)
    vel, pos, mag = (np.interp(times, rows[:, 0], rows[:, i]) for i in (1, 2, 3))
    v, p, count, most, when = vel[0], pos[0], 0, 0, 0
    for i, t in enumerate(times):
        v += alpha * (vel[i] - v)
        p += alpha * (pos[i] - p)
        over = int(mag[i] >= thresh) + int(v >= thresh)
        failed = over >= 2 or (p >= thresh and over >= 1)
        count = count + 1 if failed else max(0, count - 1)
        if count > most:
            most, when = count, t
    print("phase %.2f s: count %u at %.1f s" % (phase, most, when))
