#!/usr/bin/env python3
"""Pitch trim against airspeed in level FBWA flight, for longitudinal stability.

In level 1 g flight CL ~ 1/V^2, and with no airspeed sensor Plane's speed
scaler is SCALING_SPEED / (synthetic airspeed), so CL ~ SS^2. A stable
aircraft needs more up elevator (here: more positive pitch I) as CL rises.
Also checks the sign: positive PIDP output with positive (nose-up) rate.

Usage: ft_cgtrim.py LOG [LOG...]
"""
import sys
import numpy as np
from pymavlink import mavutil

allI, allSS, allV = [], [], []
for path in sys.argv[1:]:
    m = mavutil.mavlink_connection(path)
    R = {k: [] for k in ("PIDP", "ATT", "AETR", "GPS", "MODE", "CTUN")}
    while True:
        msg = m.recv_match(type=list(R))
        if msg is None:
            break
        R[msg.get_type()].append(msg.to_dict())
    c = lambda k, f: np.array([r[f] for r in R[k]], dtype=float)
    modes = [(r["TimeUS"] * 1e-6, int(r["Mode"])) for r in R["MODE"]]
    t = c("PIDP", "TimeUS") * 1e-6
    tar, act, I, FF = c("PIDP", "Tar"), c("PIDP", "Act"), c("PIDP", "I"), c("PIDP", "FF")
    big = np.abs(tar) > 15
    print(f"== {path}: sign check over |Tar|>15 deg/s: corr(FF, Act) {np.corrcoef(FF[big], act[big])[0, 1]:+.2f}, "
          f"mean Act when Tar>15 {np.mean(act[tar > 15]):+.1f}, when Tar<-15 {np.mean(act[tar < -15]):+.1f}")
    at = c("ATT", "TimeUS") * 1e-6
    roll, pitch = np.interp(t, at, c("ATT", "Roll")), np.interp(t, at, c("ATT", "Pitch"))
    gt = c("GPS", "TimeUS") * 1e-6
    galt, gspd = c("GPS", "Alt"), c("GPS", "Spd")
    g0 = np.median(galt[:20])
    vz = np.interp(t, gt, np.gradient(galt, gt))
    ss = np.interp(t, c("AETR", "TimeUS") * 1e-6, c("AETR", "SS"))
    fb = np.zeros(len(t), bool)
    for i, x in enumerate(t):
        cur = None
        for mt, mm in modes:
            if mt <= x:
                cur = mm
        fb[i] = cur == 5
    lvl = fb & (np.interp(t, gt, gspd) > 8) & (np.interp(t, gt, galt) - g0 > 3) & (np.abs(roll) < 8) & (np.abs(np.convolve(tar, np.ones(50) / 50, mode='same')) < 3) & (np.abs(vz) < 2.5)
    print(f"   level samples {lvl.sum() / 100:.0f} s; pitch I by synthetic airspeed (15/SS):")
    V = 15.0 / ss
    for lo, hi in ((10, 14), (14, 16), (16, 18), (18, 20), (20, 22), (22, 26)):
        sel = lvl & (V >= lo) & (V < hi)
        if sel.sum() > 30:
            print(f"     {lo}-{hi} m/s: {sel.sum() / 100:5.1f} s, pitch I median {np.median(I[sel]):+5.1f} deg, pitch attitude {np.median(pitch[sel]):+4.1f} deg")
    allI += list(I[lvl]); allSS += list(ss[lvl]); allV += list(V[lvl])
I, SS = np.array(allI), np.array(allSS)
X = np.column_stack([np.ones(len(SS)), SS ** 2])
coef, *_ = np.linalg.lstsq(X, I, rcond=None)
pred = X @ coef
r2 = 1 - np.sum((I - pred) ** 2) / np.sum((I - I.mean()) ** 2)
print(f"\nall logs: pitch I = {coef[0]:+.1f} + {coef[1]:+.1f} * SS^2  (R2 {r2:.2f}, {len(I)} samples, SS^2 {np.percentile(SS**2, 5):.2f}-{np.percentile(SS**2, 95):.2f})")
