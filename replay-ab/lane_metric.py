#!/usr/bin/env python3
'''Flow lane (re-run core 101) against the GPS lane (core 100) in a window of a
Replay output: horizontal velocity difference median / p95 / max, and the
yaw difference p95.

usage: lane_metric.py REPLAY.BIN T_FROM T_TO
'''
import sys

import numpy as np
from pymavlink import mavutil

path, t_from, t_to = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
mlog = mavutil.mavlink_connection(path, robust_parsing=True)
t0 = None
rows = {100: [], 101: []}
while True:
    m = mlog.recv_match()
    if m is None:
        break
    tu = getattr(m, 'TimeUS', None)
    if tu is None:
        continue
    if t0 is None:
        t0 = tu
    if m.get_type() == 'XKF1' and m.C in rows:
        rows[m.C].append(((tu - t0) * 1e-6, m.VN, m.VE, m.Yaw))
a = np.array(rows[100])
b = np.array(rows[101])
k = (a[:, 0] >= t_from) & (a[:, 0] <= t_to)
vn1 = np.interp(a[k, 0], b[:, 0], b[:, 1])
ve1 = np.interp(a[k, 0], b[:, 0], b[:, 2])
dv = np.hypot(vn1 - a[k, 1], ve1 - a[k, 2])
yaw1 = np.interp(a[k, 0], b[:, 0], b[:, 3])
dy = np.abs((yaw1 - a[k, 3] + 180.0) % 360.0 - 180.0)
print("dV median %.3f p95 %.3f max %.3f m/s, dyaw p95 %.2f deg (n=%d)" % (
    np.median(dv), np.percentile(dv, 95), np.max(dv), np.percentile(dy, 95), len(dv)))
