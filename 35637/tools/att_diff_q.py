#!/usr/bin/env python3
"""Rotation angle between two Replay runs' core-100 attitude quaternions (XKQ),
free of Euler folding, with the largest differences listed.

usage: att_diff_q.py A.BIN B.BIN [t0 t1]
"""
import sys

import numpy as np
from pymavlink import DFReader


def load(path):
    r = DFReader.DFReader_binary(path)
    t0 = None
    q = {}
    while True:
        m = r.recv_match(type=['XKQ', 'XKF1'])
        if m is None:
            break
        if t0 is None:
            t0 = m.TimeUS
        if m.get_type() == 'XKQ' and m.C == 100:
            q[m.TimeUS] = np.array([m.Q1, m.Q2, m.Q3, m.Q4])
    return t0, q


t0, a = load(sys.argv[1])
_, b = load(sys.argv[2])
lo = float(sys.argv[3]) if len(sys.argv) > 3 else -1e9
hi = float(sys.argv[4]) if len(sys.argv) > 4 else 1e9
ks = sorted(set(a) & set(b))
t = (np.array(ks) - t0) * 1e-6
ang = np.array([2.0 * np.degrees(np.arccos(min(1.0, abs(float(np.dot(a[k], b[k])))))) for k in ks])
i = (t >= lo) & (t <= hi)
print("records %d, rotation between the runs: median %.2f, p99 %.2f, max %.2f deg at %.2f s" %
      (int(i.sum()), np.median(ang[i]), np.percentile(ang[i], 99), ang[i].max(), t[i][np.argmax(ang[i])]))
order = np.argsort(-ang[i])[:8]
for j in sorted(order):
    print("  %.2f s  %.2f deg" % (t[i][j], ang[i][j]))
