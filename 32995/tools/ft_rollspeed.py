#!/usr/bin/env python3
"""Roll integrator against airspeed in straight FBWA flight.
Constant with speed: an aerodynamic asymmetry (moment ~ q, like the elevons').
Larger when slow (~1/V^2): a fixed moment, such as a lateral CG offset.
Larger when fast: the surfaces blowing back under load.

Usage: ft_rollspeed.py LOG [LOG...]
"""
import sys
import numpy as np
from pymavlink import mavutil

allV, allI = [], []
for path in sys.argv[1:]:
    m = mavutil.mavlink_connection(path)
    R = {k: [] for k in ("PIDR", "ATT", "AETR", "GPS", "MODE")}
    while True:
        msg = m.recv_match(type=list(R))
        if msg is None:
            break
        R[msg.get_type()].append(msg.to_dict())
    c = lambda k, f: np.array([r[f] for r in R[k]], dtype=float)
    t, I, tar = c("PIDR", "TimeUS") * 1e-6, c("PIDR", "I"), c("PIDR", "Tar")
    roll = np.interp(t, c("ATT", "TimeUS") * 1e-6, c("ATT", "Roll"))
    ss = np.interp(t, c("AETR", "TimeUS") * 1e-6, c("AETR", "SS"))
    gt, gs, ga = c("GPS", "TimeUS") * 1e-6, c("GPS", "Spd"), c("GPS", "Alt")
    modes = [(r["TimeUS"] * 1e-6, int(r["Mode"])) for r in R["MODE"]]
    fb = np.zeros(len(t), bool)
    for i, x in enumerate(t):
        cur = None
        for mt, mm in modes:
            if mt <= x:
                cur = mm
        fb[i] = cur == 5
    tar_s = np.convolve(tar, np.ones(25) / 25, mode="same")
    ok = fb & (np.interp(t, gt, gs) > 8) & (np.interp(t, gt, ga) - np.median(ga[:20]) > 3) & (np.abs(roll) < 10) & (np.abs(tar_s) < 3)
    V = 15.0 / ss
    print(f"== {path}: straight samples {ok.sum() / (1 / np.median(np.diff(t))):.0f} s")
    for lo, hi in ((9, 13), (13, 15), (15, 17), (17, 19), (19, 21), (21, 25)):
        sel = ok & (V >= lo) & (V < hi)
        if sel.sum() > 20:
            print(f"   {lo:2d}-{hi:2d} m/s: {sel.sum() / (1 / np.median(np.diff(t))):5.1f} s, roll I median {np.median(I[sel]):+5.1f} (IQR {np.percentile(I[sel], 25):+5.1f}..{np.percentile(I[sel], 75):+5.1f})")
    allV += list(V[ok]); allI += list(I[ok])
V, I = np.array(allV), np.array(allI)
for name, x in (("1/V^2 (fixed moment)", 1 / V ** 2), ("V^2 (blowback)", V ** 2)):
    X = np.column_stack([np.ones(len(x)), x / np.mean(x)])
    coef, *_ = np.linalg.lstsq(X, I, rcond=None)
    pred = X @ coef
    r2 = 1 - np.sum((I - pred) ** 2) / np.sum((I - I.mean()) ** 2)
    print(f"fit roll I = {coef[0]:+.1f} {coef[1]:+.1f} * ({name}, normalised to its mean): R2 {r2:.2f}")
print(f"all straight samples: roll I median {np.median(I):+.1f}, airspeed (synthetic) {np.percentile(V, 5):.0f}-{np.percentile(V, 95):.0f} m/s")
