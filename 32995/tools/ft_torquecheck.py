#!/usr/bin/env python3
"""Is the roll integrator trim or motor torque? Track roll I against throttle:
long glides (throttle under 5% for 6 s or more) and how I moves through them,
and the correlation of I with throttle low-passed at the integrator's own pace.

Usage: ft_torquecheck.py LOG [LOG...]
"""
import math
import sys
import numpy as np
from pymavlink import mavutil

for path in sys.argv[1:]:
    m = mavutil.mavlink_connection(path)
    R = {k: [] for k in ("PIDR", "PIDP", "CTUN", "GPS", "MODE", "ATT")}
    while True:
        msg = m.recv_match(type=list(R))
        if msg is None:
            break
        R[msg.get_type()].append(msg.to_dict())
    c = lambda k, f: np.array([r[f] for r in R[k]], dtype=float)
    ct, thr = c("CTUN", "TimeUS") * 1e-6, c("CTUN", "ThO")
    rt, rI, rTar = c("PIDR", "TimeUS") * 1e-6, c("PIDR", "I"), c("PIDR", "Tar")
    pt, pI = c("PIDP", "TimeUS") * 1e-6, c("PIDP", "I")
    gt, gs, ga = c("GPS", "TimeUS") * 1e-6, c("GPS", "Spd"), c("GPS", "Alt")
    at, roll = c("ATT", "TimeUS") * 1e-6, c("ATT", "Roll")
    g0 = np.median(ga[:20])
    modes = [(r["TimeUS"] * 1e-6, int(r["Mode"])) for r in R["MODE"]]
    def fbwa(x):
        cur = None
        for mt, mm in modes:
            if mt <= x:
                cur = mm
        return cur == 5
    air = np.array([fbwa(x) for x in ct]) & (np.interp(ct, gt, gs) > 8) & (np.interp(ct, gt, ga) - g0 > 3)
    print(f"== {path}: airborne FBWA {air.sum() / 25:.0f} s, throttle median {np.median(thr[air]):.0f}%")
    # glides
    low = air & (thr < 5)
    i = 0
    n = len(ct)
    while i < n:
        if low[i]:
            j = i
            while j + 1 < n and low[j + 1]:
                j += 1
            if ct[j] - ct[i] >= 6:
                ri0, ri1 = np.interp(ct[i], rt, rI), np.interp(ct[j], rt, rI)
                pi0, pi1 = np.interp(ct[i], pt, pI), np.interp(ct[j], pt, pI)
                # mean |roll| and |roll target rate| during, to show it was mostly straight
                w = (at >= ct[i]) & (at <= ct[j])
                print(f"   glide {ct[i]:7.1f}-{ct[j]:7.1f} s ({ct[j] - ct[i]:4.1f} s): roll I {ri0:+5.1f} -> {ri1:+5.1f}, pitch I {pi0:+5.1f} -> {pi1:+5.1f}, "
                      f"throttle before {np.median(thr[max(0, i - 75):i]) if i > 0 else float('nan'):.0f}%, mean |roll| {np.mean(np.abs(roll[w])):.0f} deg")
            i = j + 1
        else:
            i += 1
    # powered stretches for contrast: roll I at high throttle
    for lo, hi in ((0, 5), (5, 30), (30, 60), (60, 101)):
        sel = air & (thr >= lo) & (thr < hi)
        if sel.sum() > 25:
            print(f"   throttle {lo:3d}-{hi:3d}%: {sel.sum() / 25:5.1f} s, roll I median {np.median(np.interp(ct[sel], rt, rI)):+5.1f}, pitch I median {np.median(np.interp(ct[sel], pt, pI)):+5.1f}")
    # correlation with throttle low-passed at several time constants
    fs = 25.0
    for tau in (1, 3, 8):
        a = 1 - math.exp(-1 / (fs * tau))
        f = np.empty_like(thr); acc = thr[0]
        for k, v in enumerate(thr):
            acc += a * (v - acc); f[k] = acc
        ri = np.interp(ct, rt, rI)
        sel = air
        r = np.corrcoef(f[sel], ri[sel])[0, 1]
        slope = np.polyfit(f[sel], ri[sel], 1)
        print(f"   roll I vs throttle low-passed {tau} s: r {r:+.2f}, roll I = {slope[1]:+.1f} {slope[0]:+.3f} * throttle%")
