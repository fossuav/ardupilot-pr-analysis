#!/usr/bin/env python3
"""Compare replayed EKF runs of one log: baseline against variants.

usage: ab.py LOG_NUMBER base_dir variant_dir [variant_dir...]
Each dir holds logs/00000001.BIN from a full-rate replay (EKF core 100).
"""
import sys

import numpy as np
from pymavlink import mavutil

G = 9.80665
GLITCH_BIT = 1 << 14   # nav_filter_status.gps_glitching


def load(path):
    m = mavutil.mavlink_connection(path)
    k1, k4, gps = [], [], []
    while True:
        x = m.recv_match(type=['XKF1', 'XKF4', 'GPS'])
        if x is None:
            break
        t = x.get_type()
        if t == 'XKF1' and x.C == 100:
            k1.append((x.TimeUS * 1e-6, x.VN, x.VE, x.VD, x.PD))
        elif t == 'XKF4' and x.C == 100:
            k4.append((x.TimeUS * 1e-6, x.SV, x.SP, x.SH, x.SS))
        elif t == 'GPS' and getattr(x, 'I', 0) == 0 and x.Status >= 3:
            c = np.radians(x.GCrs)
            gps.append((x.TimeUS * 1e-6, x.Spd * np.cos(c), x.Spd * np.sin(c), x.VZ))
    return np.array(k1), np.array(k4), np.array(gps)


def figures(k1):
    t = np.arange(k1[0, 0], k1[-1, 0], 0.01)
    v = np.stack([np.interp(t, k1[:, 0], k1[:, i]) for i in (1, 2, 3)], axis=1)
    a = np.gradient(v, 0.01, axis=0)
    f = np.zeros_like(a)
    for i in range(1, len(a)):
        f[i] = 0.05 * a[i] + 0.95 * f[i - 1]
    mag = np.linalg.norm(f, axis=1)
    hot = mag > 2 * G
    segs, i = [], 0
    while i < len(t):
        if hot[i]:
            j = i
            while j < len(t) and (hot[j] or hot[j:j + 100].any()):
                j += 1
            segs.append((t[i] - 1.0, t[min(j, len(t) - 1)] + 2.0, mag[i:j].max() / G))
            i = j
        i += 1
    return segs


def vel_at(k1, t):
    return np.stack([np.interp(t, k1[:, 0], k1[:, i]) for i in (1, 2, 3)], axis=1)


def summary(name, k1, k4, gps, segs, base_k1):
    glitch = (k4[:, 4].astype(int) & GLITCH_BIT) != 0
    dt = np.diff(k4[:, 0], prepend=k4[0, 0])
    steps = np.abs(np.diff(k1[:, 4]))
    big = np.where(steps > 0.3)[0]
    print(f"  {name}: gps_glitching {dt[glitch].sum():.2f} s; PD steps > 0.3 m: "
          + (", ".join(f"{k1[i + 1, 0]:.1f}s {k1[i + 1, 4] - k1[i, 4]:+.1f}" for i in big) or "none"))
    for a0, a1, peak in segs:
        w = (k4[:, 0] >= a0) & (k4[:, 0] <= a1)
        wg = (gps[:, 0] >= a0) & (gps[:, 0] <= a1)
        wb = (k1[:, 0] >= a0) & (k1[:, 0] <= a1)
        dv = np.linalg.norm(vel_at(k1, k1[wb, 0]) - vel_at(base_k1, k1[wb, 0]), axis=1).max()
        # GPS shifted by the lag that fits it best is the nearest thing to truth here
        tg = gps[wg, 0]
        best = min(np.arange(0, 1.01, 0.01),
                   key=lambda L: np.mean(np.sum((gps[wg, 1:4] - vel_at(base_k1, tg - L)) ** 2, axis=1)))
        e_true = np.sqrt(np.mean(np.sum((gps[wg, 1:4] - vel_at(k1, tg - best)) ** 2, axis=1)))
        print(f"    {a0 + 1:6.1f}s {peak:3.1f} g  SV {k4[w, 1].max():4.2f}  SP {k4[w, 2].max():4.2f}  "
              f"SH {k4[w, 3].max():4.2f}  |dV vs base| {dv:4.2f}  EKF vs GPS@{best:.2f}s rms {e_true:4.2f}")


def main():
    n = sys.argv[1]
    dirs = sys.argv[2:]
    data = {d: load(f"{d}/logs/00000001.BIN") for d in dirs}
    base_k1 = data[dirs[0]][0]
    segs = figures(base_k1)
    quiet_note = []
    print(f"log {n}: {len(segs)} figures above 2 g")
    for d in dirs:
        k1, k4, gps = data[d]
        summary(d.split('/')[-1], k1, k4, gps, segs, base_k1)
        dv = np.linalg.norm(k1[:, 1:4] - vel_at(base_k1, k1[:, 0]), axis=1)
        quiet_note.append(f"{d.split('/')[-1]} max |dV| over the log {dv.max():.3f} m/s")
    print("  " + "; ".join(quiet_note))


if __name__ == '__main__':
    main()
