#!/usr/bin/env python3
"""Level-flight elevon PWM (the trim the integrator is carrying) and a
first-order-plus-delay fit of each axis' rate response, from FBWA flight.

Plant model, per axis, on 100 Hz PIDR/PIDP:
    rate[k+1] = a*rate[k] + b*u[k-d] + c,   u = clipped total output / speed scaler
time constant T = -dt/ln(a), steady-state gain K = b/(1-a) (deg/s per deg of
output per unit scaler), so the FF that cancels it is 1/K.

Usage: ft_trimfit.py LOG [LOG...]

The plant fit was degenerate on the 2026-12-05 wing logs (one-step
coefficient 0.97-0.99 at 100 Hz): its FF disagreed with every other
estimate. Trust the trim half; treat the fit as a diagnostic only.
"""
import math
import sys

import numpy as np
from pymavlink import mavutil


def load(path):
    m = mavutil.mavlink_connection(path)
    d = {k: [] for k in ("PIDR", "PIDP", "ATT", "AETR", "GPS", "MODE", "RCOU", "CTUN")}
    prm = {}
    while True:
        msg = m.recv_match(type=list(d) + ["PARM"])
        if msg is None:
            break
        if msg.get_type() == "PARM":
            prm[msg.Name] = msg.Value
        else:
            d[msg.get_type()].append(msg.to_dict())
    return d, prm


def col(rows, f):
    return np.array([r[f] for r in rows], dtype=float)


def mode_mask(modes, t, want):
    out = np.zeros(len(t), dtype=bool)
    for i, x in enumerate(t):
        cur = None
        for mt, mm in modes:
            if mt <= x:
                cur = mm
        out[i] = cur == want
    return out


for path in sys.argv[1:]:
    d, prm = load(path)
    print(f"\n=== {path}")
    modes = [(r["TimeUS"] * 1e-6, int(r["Mode"])) for r in d["MODE"]]
    gt = col(d["GPS"], "TimeUS") * 1e-6
    gspd, galt = col(d["GPS"], "Spd"), col(d["GPS"], "Alt")
    g0 = np.median(galt[:20])
    at = col(d["ATT"], "TimeUS") * 1e-6
    roll, pitch = col(d["ATT"], "Roll"), col(d["ATT"], "Pitch")
    # level flight on RCOU's clock, auto-trim's own conditions plus steady height
    rt = col(d["RCOU"], "TimeUS") * 1e-6
    ct = col(d["CTUN"], "TimeUS") * 1e-6
    navr = np.interp(rt, ct, col(d["CTUN"], "NavRoll"))
    navp = np.interp(rt, ct, col(d["CTUN"], "NavPitch"))
    spd = np.interp(rt, gt, gspd)
    hgt = np.interp(rt, gt, galt) - g0
    vz = np.gradient(np.interp(rt, gt, galt), rt)
    level = (mode_mask(modes, rt, 5) & (spd > 8) & (hgt > 3) & (np.abs(navr) < 7) & (np.abs(navp) < 7)
             & (np.abs(np.interp(rt, at, roll)) < 8) & (np.abs(vz) < 1.5))
    c3, c5 = col(d["RCOU"], "C3"), col(d["RCOU"], "C5")
    tho = np.interp(rt, ct, col(d["CTUN"], "ThO"))
    print(f"level FBWA {level.sum() / 25:.0f} s at {np.median(spd[level]):.1f} m/s ground speed, throttle median {np.median(tho[level]):.0f}%:")
    for name, c, trim in (("SERVO3 (left elevon)", c3, prm["SERVO3_TRIM"]), ("SERVO5 (right elevon, reversed)", c5, prm["SERVO5_TRIM"])):
        med = np.median(c[level])
        print(f"   {name}: trim {trim:.0f}, level-flight PWM median {med:.0f} (IQR {np.percentile(c[level], 25):.0f}-{np.percentile(c[level], 75):.0f}), shift {med - trim:+.0f} us")
    # throttle band split, for torque-driven roll trim
    for lo, hi in ((0, 20), (20, 50), (50, 101)):
        sel = level & (tho >= lo) & (tho < hi)
        if sel.sum() > 25:
            print(f"   throttle {lo}-{hi}%: {sel.sum() / 25:.0f} s, C3 {np.median(c3[sel]):.0f}, C5 {np.median(c5[sel]):.0f}")
    # plant fits
    st = col(d["AETR"], "TimeUS") * 1e-6
    ss = col(d["AETR"], "SS")
    for axis, msg in (("roll", "PIDR"), ("pitch", "PIDP")):
        rows = d[msg]
        t = col(rows, "TimeUS") * 1e-6
        dt = float(np.median(np.diff(t)))
        if dt > 0.02:
            print(f"-- {axis}: {1 / dt:.0f} Hz, too slow to fit")
            continue
        act = col(rows, "Act")
        tot = np.clip(col(rows, "FF") + col(rows, "P") + col(rows, "I") + col(rows, "D") + col(rows, "DFF"), -45, 45)
        sc = np.interp(t, st, ss)
        u = tot / sc
        air = mode_mask(modes, t, 5) & (np.interp(t, gt, gspd) > 8) & (np.interp(t, gt, galt) - g0 > 3)
        # contiguous samples only (no gaps)
        ok = np.concatenate([[False], np.abs(np.diff(t) - dt) < 0.5 * dt])
        best = None
        for dly in range(0, 16):
            k = np.arange(dly + 1, len(t) - 1)
            sel = air[k] & air[k + 1] & ok[k + 1] & ok[k]
            k = k[sel]
            X = np.column_stack([act[k], u[k - dly], np.ones(len(k))])
            y = act[k + 1]
            coef, res, *_ = np.linalg.lstsq(X, y, rcond=None)
            pred = X @ coef
            r2 = 1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)
            if best is None or r2 > best[0]:
                best = (r2, dly, coef)
        r2, dly, (a, b, c) = best
        T = -dt / math.log(a) if 0 < a < 1 else float("nan")
        K = b / (1 - a)
        print(f"-- {axis}: delay {dly * dt * 1000:.0f} ms, time constant {T * 1000:.0f} ms, gain {K:.2f} deg/s per deg/scaler"
              f" -> FF {1 / K:.3f}; one-step R2 {r2:.4f}")
