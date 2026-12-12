#!/usr/bin/env python3
"""GPS velocity error against the replayed EKF, by acceleration and attitude.

usage: gps_g.py REPLAY_LOG [REPLAY_LOG...]   (full-rate replay output; EKF core 100)

For each GPS sample the error is GPS velocity minus the EKF's output velocity at
the sample's receive time less a lag. The acceleration is EKF3's accNavMag rebuilt
from the EKF velocity: d(vel)/dt on a 100 Hz grid, low-passed 0.05/0.95 a step.
"""
import math
import sys

import numpy as np
from pymavlink import mavutil

G = 9.80665
NOMINAL_LAG = 0.12


def load(path):
    m = mavutil.mavlink_connection(path)
    k1, k4, gps, gpa = [], [], [], []
    while True:
        x = m.recv_match(type=['XKF1', 'XKF4', 'GPS', 'GPA'])
        if x is None:
            break
        t = x.get_type()
        if t == 'XKF1' and x.C == 100:
            k1.append((x.TimeUS * 1e-6, x.VN, x.VE, x.VD, x.Roll, x.Pitch))
        elif t == 'XKF4' and x.C == 100:
            k4.append((x.TimeUS * 1e-6, x.SV, x.SP, x.SH))
        elif t == 'GPS' and getattr(x, 'I', 0) == 0 and x.Status >= 3:
            c = math.radians(x.GCrs)
            gps.append((x.TimeUS * 1e-6, x.Spd * math.cos(c), x.Spd * math.sin(c), x.VZ, x.NSats, x.HDop))
        elif t == 'GPA' and getattr(x, 'I', 0) == 0:
            gpa.append((x.TimeUS * 1e-6, x.SAcc))
    return np.array(k1), np.array(k4), np.array(gps), np.array(gpa)


def acc_nav_mag(k1):
    t = np.arange(k1[0, 0], k1[-1, 0], 0.01)
    v = np.stack([np.interp(t, k1[:, 0], k1[:, i]) for i in (1, 2, 3)], axis=1)
    a = np.gradient(v, 0.01, axis=0)
    f = np.zeros_like(a)
    for i in range(1, len(a)):
        f[i] = 0.05 * a[i] + 0.95 * f[i - 1]
    return t, np.linalg.norm(f, axis=1), np.linalg.norm(a - np.array([0, 0, G]), axis=1)


def ekf_vel(k1, t):
    return np.stack([np.interp(t, k1[:, 0], k1[:, i]) for i in (1, 2, 3)], axis=1)


def main():
    rows = []
    figs = []
    for path in sys.argv[1:]:
        k1, k4, gps, gpa = load(path)
        ta, amag, fmag = acc_nav_mag(k1)
        tg = gps[:, 0]
        vg = gps[:, 1:4]
        tl = tg - NOMINAL_LAG
        e_nom = np.linalg.norm(vg - ekf_vel(k1, tl), axis=1)
        a_at = np.interp(tl, ta, amag) / G
        roll = np.interp(tl, k1[:, 0], k1[:, 4])
        pitch = np.interp(tl, k1[:, 0], k1[:, 5])
        sacc = np.interp(tg, gpa[:, 0], gpa[:, 1]) if len(gpa) else np.zeros_like(tg)
        lags = np.arange(0.0, 1.01, 0.01)
        quiet = a_at < 1.0
        rms = [np.sqrt(np.mean(np.sum((vg[quiet] - ekf_vel(k1, tg[quiet] - L)) ** 2, axis=1))) for L in lags]
        print(f"{path}: {len(tg)} GPS samples; best lag below 1 g {lags[int(np.argmin(rms))]:.2f} s "
              f"(rms {min(rms):.2f} m/s; at 0.12 s {rms[12]:.2f})")
        for i in range(len(tg)):
            rows.append((a_at[i], e_nom[i], roll[i], pitch[i], gps[i, 4], sacc[i]))
        # figures: kinematic acceleration above 2 g, merged across gaps under 1 s
        hot = amag > 2 * G
        segs = []
        i = 0
        while i < len(ta):
            if hot[i]:
                j = i
                while j < len(ta) and (hot[j] or (j + 100 < len(ta) and hot[j:j + 100].any())):
                    j += 1
                segs.append((ta[i], ta[min(j, len(ta) - 1)]))
                i = j
            i += 1
        for a0, a1 in segs:
            w = (tg >= a0 - 1.0) & (tg <= a1 + 2.0)
            if w.sum() < 3:
                continue
            best = min(lags, key=lambda L: np.mean(np.sum((vg[w] - ekf_vel(k1, tg[w] - L)) ** 2, axis=1)))
            e_best = np.linalg.norm(vg[w] - ekf_vel(k1, tg[w] - best), axis=1)
            sel = (ta >= a0) & (ta <= a1)
            ksel = (k4[:, 0] >= a0 - 1) & (k4[:, 0] <= a1 + 2)
            ksel1 = (k1[:, 0] >= a0) & (k1[:, 0] <= a1)
            figs.append((path.split('/')[-3], a0, a1, amag[sel].max() / G, fmag[sel].max() / G, best,
                         e_nom[w].max(), e_best.max(), gps[w, 4].min(), sacc[w].max(),
                         k4[ksel, 1].max() if ksel.any() else float('nan'),
                         np.abs(k1[ksel1, 5]).max(), np.abs(k1[ksel1, 4]).max()))
    r = np.array(rows)
    print("\nGPS velocity error at the 0.12 s lag, by accNavMag at the fusion time")
    print("  accel g   n     median   p90    max   (m/s)")
    for lo in range(0, 8):
        s = (r[:, 0] >= lo) & (r[:, 0] < lo + 1)
        if s.sum():
            e = r[s, 1]
            print(f"  {lo}-{lo + 1}    {s.sum():5d}   {np.median(e):5.2f}  {np.percentile(e, 90):5.2f}  {e.max():5.2f}")
    print("\nBelow 3 g, by attitude")
    for name, s in (("level-ish (|pitch|<45, |roll|<60)", (np.abs(r[:, 3]) < 45) & (np.abs(r[:, 2]) < 60)),
                    ("steep (|pitch| 45-90 or |roll| 60-120)", ((np.abs(r[:, 3]) >= 45) | ((np.abs(r[:, 2]) >= 60) & (np.abs(r[:, 2]) < 120)))),
                    ("inverted (|roll| >= 120)", np.abs(r[:, 2]) >= 120)):
        s = s & (r[:, 0] < 3)
        if s.sum():
            e = r[s, 1]
            print(f"  {name:40s} n {s.sum():5d}  median {np.median(e):5.2f}  p90 {np.percentile(e, 90):5.2f}  max {e.max():5.2f}")
    print("\nFigures (accNavMag > 2 g): log, t0-t1, peak accNavMag g, peak specific force g, best lag s,"
          " max err @0.12, max err @best, min sats, max SAcc, peak SV, max |pitch|, max |roll|")
    for f in figs:
        print(f"  {f[0]:>7s} {f[1]:6.1f}-{f[2]:6.1f}  {f[3]:4.1f}  {f[4]:4.1f}  {f[5]:4.2f}  {f[6]:5.2f}  {f[7]:5.2f}"
              f"  {f[8]:3.0f}  {f[9]:4.2f}  {f[10]:4.2f}  {f[11]:5.1f}  {f[12]:5.1f}")


if __name__ == '__main__':
    main()
