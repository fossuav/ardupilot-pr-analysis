#!/usr/bin/env python3
"""Replay A/B of EK3_OPTIONS bit 4 (GPS high-g deweighting) on one flight.

usage: ab_replay.py FLIGHT.BIN OFF.BIN ON.BIN [t0 t1 label]...

Checks the ON replay (the flight's own setting) reproduces the flight's core 0,
then compares OFF against ON: velocity, attitude and height differences, and
the peak XKF4.SV/SP/SH per window. Times are seconds from each log's first
message, which Replay keeps aligned with the flight.
"""
import math
import sys

import numpy as np
from pymavlink import DFReader


def load(path, core_min):
    r = DFReader.DFReader_binary(path)
    t0 = None
    x1, x4 = {}, {}
    while True:
        m = r.recv_match(type=['XKF1', 'XKF4'])
        if m is None:
            break
        if t0 is None:
            t0 = m.TimeUS
        if core_min == 0 and m.C != 0:
            continue
        if core_min == 100 and m.C != 100:
            continue
        t = m.TimeUS
        if m.get_type() == 'XKF1':
            x1[t] = (m.Roll, m.Pitch, m.Yaw, m.VN, m.VE, m.VD, m.PD)
        else:
            x4[t] = (m.SV, m.SP, m.SH)
    return x1, x4


flight = load(sys.argv[1], 0)
off = load(sys.argv[2], 100)
on = load(sys.argv[3], 100)
wins = [(float(sys.argv[i]), float(sys.argv[i + 1]), sys.argv[i + 2]) for i in range(4, len(sys.argv), 3)]
first_us = min(flight[0])


def common(a, b):
    ks = sorted(set(a) & set(b))
    return ks, np.array([a[k] for k in ks]), np.array([b[k] for k in ks])


# reproduction
ks, f, o = common(flight[0], on[0])
print("reproduction (flight core 0 against the ON replay): %d common XKF1 records of %d" % (len(ks), len(flight[0])))
if ks:
    dv = np.abs(f[:, 3:6] - o[:, 3:6]).max()
    dp = np.abs(f[:, 6] - o[:, 6]).max()
    print("  max |dV| %.2e m/s, max |dPD| %.2e m" % (dv, dp))
ks4, f4, o4 = common(flight[1], on[1])
if ks4:
    print("  XKF4 SV/SP/SH max |diff| %.3f %.3f %.3f" % tuple(np.abs(f4 - o4).max(axis=0)))

# A/B
ks, a, b = common(off[0], on[0])
t = (np.array(ks) - first_us) * 1e-6
dvel = np.linalg.norm(a[:, 3:6] - b[:, 3:6], axis=1)


def angdiff(x, y):
    return np.abs((x - y + 180.0) % 360.0 - 180.0)


datt = np.maximum.reduce([angdiff(a[:, 0], b[:, 0]), angdiff(a[:, 1], b[:, 1]), angdiff(a[:, 2], b[:, 2])])
dpd = np.abs(a[:, 6] - b[:, 6])
moving = np.linalg.norm(b[:, 3:5], axis=1) > 1.0
print("\nA/B, OFF against ON, %d records" % len(ks))
print("  velocity difference: median %.3f, p99 %.3f, max %.3f m/s (moving: median %.3f, max %.3f)" %
      (np.median(dvel), np.percentile(dvel, 99), dvel.max(), np.median(dvel[moving]) if moving.any() else 0,
       dvel[moving].max() if moving.any() else 0))
print("  attitude difference (largest Euler axis): max %.2f deg at %.1f s" % (datt.max(), t[np.argmax(datt)]))
print("  height difference: max %.2f m at %.1f s" % (dpd.max(), t[np.argmax(dpd)]))
print("  first record that differs: %s" %
      ("%.2f s" % t[np.argmax((dvel > 0) | (dpd > 0))] if ((dvel > 0) | (dpd > 0)).any() else "none"))

ks4, a4, b4 = common(off[1], on[1])
t4 = (np.array(ks4) - first_us) * 1e-6
print("\n  window                      SV off   SV on   SP off   SP on   SH off   SH on")
for lo, hi, label in wins:
    i = (t4 >= lo) & (t4 <= hi)
    if not i.any():
        continue
    print("  %-26s %7.2f %7.2f %8.2f %7.2f %8.2f %7.2f" %
          (label, a4[i, 0].max(), b4[i, 0].max(), a4[i, 1].max(), b4[i, 1].max(), a4[i, 2].max(), b4[i, 2].max()))
