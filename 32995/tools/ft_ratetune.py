#!/usr/bin/env python3
"""Offline fixed-wing rate-loop analysis of FBWA flight, replaying AP_AutoTune's
FF estimate (libraries/APM_Control/AP_AutoTune.cpp) on logged PIDR/PIDP.

For each log and axis:
  - FF per event, as AUTOTUNE computes it: peak 0.75 Hz-filtered actuator
    without I, over peak 0.75 Hz-filtered rate times the speed scaler;
  - a least-squares FF over every airborne FBWA sample with real rate;
  - the I term's mean in straight and level flight (the trim it carries);
  - how much of the output came from P, I and FF, and how often it clipped;
  - tracking: rate error RMS, and the dominant frequency of the error.

Usage: ft_ratetune.py LOG [LOG...]
"""
import math
import sys

import numpy as np
from pymavlink import mavutil


def load(path):
    m = mavutil.mavlink_connection(path)
    d = {k: [] for k in ("PIDR", "PIDP", "ATT", "AETR", "GPS", "MODE", "CTUN", "RCOU")}
    params = {}
    while True:
        msg = m.recv_match(type=list(d.keys()) + ["PARM"])
        if msg is None:
            break
        t = msg.get_type()
        if t == "PARM":
            params[msg.Name] = msg.Value
            continue
        d[t].append(msg.to_dict())
    return d, params


def arr(rows, *fields):
    return [np.array([r[f] for r in rows], dtype=float) for f in fields]


def lpf(x, fs, fc):
    alpha = 1.0 - math.exp(-2 * math.pi * fc / fs)
    y = np.empty_like(x)
    acc = x[0]
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def mode_at(modes, t):
    cur = None
    for mt, mm in modes:
        if mt <= t:
            cur = mm
        else:
            break
    return cur


def analyse(path):
    d, prm = load(path)
    modes = [(r["TimeUS"] * 1e-6, int(r["Mode"])) for r in d["MODE"]]
    gt, gspd, galt = arr(d["GPS"], "TimeUS", "Spd", "Alt")
    gt *= 1e-6
    ground_alt = np.median(galt[:20])
    st, ss = arr(d["AETR"], "TimeUS", "SS")
    st *= 1e-6
    at, droll, roll, dpitch, pitch = arr(d["ATT"], "TimeUS", "DesRoll", "Roll", "DesPitch", "Pitch")
    at *= 1e-6
    ct, tho = arr(d["CTUN"], "TimeUS", "ThO")
    ct *= 1e-6
    print(f"\n=== {path}")
    out = {}
    for axis, msg, gain_ff, att_limit, tau, des, act_att in (
            ("roll", "PIDR", prm["RLL_RATE_FF"], prm["ROLL_LIMIT_DEG"], prm["RLL2SRV_TCONST"], droll, roll),
            ("pitch", "PIDP", prm["PTCH_RATE_FF"],
             min(abs(prm["PTCH_LIM_MAX_DEG"]), abs(prm["PTCH_LIM_MIN_DEG"])), prm["PTCH2SRV_TCONST"], dpitch, pitch)):
        t, tar, act, P, I, D, FF, DFF, Dmod = arr(d[msg], "TimeUS", "Tar", "Act", "P", "I", "D", "FF", "DFF", "Dmod")
        t *= 1e-6
        fs = 1.0 / np.median(np.diff(t))
        # airborne FBWA: GPS speed over 7 m/s, 3 m above the start, mode 5
        spd = np.interp(t, gt, gspd)
        hgt = np.interp(t, gt, galt) - ground_alt
        fbwa = np.array([mode_at(modes, x) == 5 for x in t])
        air = (spd > 7) & (hgt > 3) & fbwa
        scaler = np.interp(t, st, ss)
        ang_err = np.interp(t, at, des) - np.interp(t, at, act_att)
        total = FF + P + D + DFF + I
        clipped = np.clip(total, -45, 45) - I
        act_f = lpf(clipped, fs, 0.75)
        rate_f = lpf(act, fs, 0.75)
        tar_f = lpf(tar, fs, 4.0)
        rmax = 120.0  # AUTOTUNE_LEVEL 8's rmax; RLL2SRV_RMAX/PTCH2SRV_RMAX are 0
        thr1 = 0.4 * min(att_limit / tau, rmax)
        thr2 = 0.25 * thr1
        # AUTOTUNE's event state machine
        state = 0
        events = []
        for i in range(len(t)):
            if not air[i]:
                state = 0
                continue
            in_att = abs(ang_err[i]) >= 0.3 * att_limit
            if state == 0:
                if tar_f[i] > thr1 and in_att:
                    state, i0, mxa, mxr = 1, i, 0.0, 0.0
                elif tar_f[i] < -thr1 and in_att:
                    state, i0, mna, mnr = -1, i, 0.0, 0.0
                continue
            if state == 1:
                mxa, mxr = max(mxa, act_f[i]), max(mxr, rate_f[i])
                if tar_f[i] < thr2:
                    if (t[i] - t[i0]) >= 0.1 and mxr > 0.01 * rmax:
                        events.append((t[i0], t[i], mxa / (mxr * scaler[i]), mxr, mxa, scaler[i]))
                    state = 0
            elif state == -1:
                mna, mnr = min(mna, act_f[i]), min(mnr, rate_f[i])
                if tar_f[i] > -thr2:
                    if (t[i] - t[i0]) >= 0.1 and mnr < -0.01 * rmax:
                        events.append((t[i0], t[i], mna / (mnr * scaler[i]), mnr, mna, scaler[i]))
                    state = 0
        # least-squares FF on airborne samples with real rate (filtered, I removed)
        sel = air & (np.abs(rate_f) > 0.25 * thr1)
        x = (scaler * rate_f)[sel]
        y = act_f[sel]
        ff_ls = float(np.dot(x, y) / np.dot(x, x)) if sel.sum() > 50 else float("nan")
        # trim: I in straight and level flight (small target, small roll)
        rollnow = np.interp(t, at, roll)
        level = air & (np.abs(tar) < 3) & (np.abs(rollnow) < 8)
        err = tar - act
        # error spectrum peak (airborne samples only, detrended)
        e = err[air] - np.mean(err[air]) if air.sum() > 256 else None
        peak_hz = float("nan")
        if e is not None:
            spec = np.abs(np.fft.rfft(e * np.hanning(len(e))))
            freqs = np.fft.rfftfreq(len(e), 1 / fs)
            band = (freqs > 0.5) & (freqs < fs / 2 - 1)
            peak_hz = float(freqs[band][np.argmax(spec[band])])
        ffs = np.array([ev[2] for ev in events])
        print(f"-- {axis}: {fs:.0f} Hz, airborne FBWA {air.sum() / fs:.0f} s, scaler median {np.median(scaler[air]):.2f} "
              f"(range {np.percentile(scaler[air], 5):.2f}-{np.percentile(scaler[air], 95):.2f}), event threshold {thr1:.0f} deg/s")
        print(f"   flown FF {gain_ff:.3f}; AUTOTUNE events {len(events)}: FF median {np.median(ffs) if len(ffs) else float('nan'):.3f}"
              f" (IQR {np.percentile(ffs, 25) if len(ffs) else float('nan'):.3f}-{np.percentile(ffs, 75) if len(ffs) else float('nan'):.3f});"
              f" least squares FF {ff_ls:.3f} over {sel.sum() / fs:.0f} s")
        for ev in events:
            print(f"     event {ev[0]:7.1f}-{ev[1]:7.1f} s  peak rate {ev[3]:7.1f} deg/s  peak actuator {ev[4]:6.1f}  scaler {ev[5]:.2f}  FF {ev[2]:.3f}")
        print(f"   level flight {level.sum() / fs:.0f} s: I mean {np.mean(I[level]) if level.any() else float('nan'):+.2f} deg"
              f" (SD {np.std(I[level]) if level.any() else float('nan'):.2f}); output clipped at 45 deg {100 * np.mean(np.abs(total[air]) >= 45):.2f}% of airborne time")
        share = {k: np.mean(np.abs(v[air])) for k, v in (("FF", FF), ("P", P), ("I", I), ("D", D))}
        print("   mean |term| airborne (deg): " + ", ".join(f"{k} {v:.2f}" for k, v in share.items()))
        print(f"   rate error RMS {np.sqrt(np.mean(err[air] ** 2)):.1f} deg/s, |Tar| RMS {np.sqrt(np.mean(tar[air] ** 2)):.1f}, "
              f"error spectrum peak {peak_hz:.2f} Hz; Dmod min {np.min(Dmod[air]) if air.any() else float('nan'):.2f}")
        out[axis] = dict(events=events, ff_ls=ff_ls, I_level=float(np.mean(I[level])) if level.any() else float("nan"))
    # throttle and pitch in straight and level, steady-speed flight
    ctr = np.interp(ct, at, roll)
    ctp = np.interp(ct, at, pitch)
    cspd = np.interp(ct, gt, gspd)
    chgt = np.interp(ct, gt, galt) - ground_alt
    cmode = np.array([mode_at(modes, x) == 5 for x in ct])
    vz = np.gradient(np.interp(ct, gt, galt), ct)
    lv = cmode & (cspd > 7) & (chgt > 3) & (np.abs(ctr) < 8) & (np.abs(vz) < 1.0)
    if lv.any():
        print(f"-- level cruise {lv.sum() / 25:.0f} s: throttle median {np.median(tho[lv]):.0f}% (IQR {np.percentile(tho[lv], 25):.0f}-{np.percentile(tho[lv], 75):.0f}),"
              f" pitch median {np.median(ctp[lv]):+.1f} deg, ground speed median {np.median(cspd[lv]):.1f} m/s")
    return out, prm


if __name__ == "__main__":
    for p in sys.argv[1:]:
        analyse(p)
