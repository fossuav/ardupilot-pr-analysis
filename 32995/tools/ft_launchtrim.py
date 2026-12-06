#!/usr/bin/env python3
"""Roll and pitch, and the I terms, in the seconds after each launch:
the integrator starts from zero, so an untrimmed wing flies off-trim until it fills.
Launch = first sample with GPS ground speed over 7 m/s after arming (or a TAKEOFF
trigger time given as LOG:SECONDS)."""
import sys
import numpy as np
from pymavlink import mavutil

for arg in sys.argv[1:]:
    path, _, t0s = arg.partition(":")
    m = mavutil.mavlink_connection(path)
    rows = {"ATT": [], "PIDR": [], "PIDP": [], "GPS": []}
    while True:
        msg = m.recv_match(type=list(rows))
        if msg is None:
            break
        rows[msg.get_type()].append(msg.to_dict())
    c = lambda k, f: np.array([r[f] for r in rows[k]], dtype=float)
    gt, gs = c("GPS", "TimeUS") * 1e-6, c("GPS", "Spd")
    if t0s:
        t0 = float(t0s)
    else:
        t0 = gt[np.argmax(gs > 7)]
    at, roll, pitch = c("ATT", "TimeUS") * 1e-6, c("ATT", "Roll"), c("ATT", "Pitch")
    droll, dpitch = c("ATT", "DesRoll"), c("ATT", "DesPitch")
    rt, ri = c("PIDR", "TimeUS") * 1e-6, c("PIDR", "I")
    pt, pi = c("PIDP", "TimeUS") * 1e-6, c("PIDP", "I")
    print(f"== {path} launch at {t0:.2f} s (log time)")
    print("   +s   roll  desroll  rollI   pitch  despitch  pitchI")
    for dt in (0, 0.5, 1, 1.5, 2, 3, 4, 6, 8, 10, 15):
        x = t0 + dt
        print(f"  {dt:4.1f} {np.interp(x, at, roll):6.1f} {np.interp(x, at, droll):7.1f} {np.interp(x, rt, ri):6.1f}"
              f"  {np.interp(x, at, pitch):6.1f} {np.interp(x, at, dpitch):8.1f} {np.interp(x, pt, pi):7.1f}")
    w = (at > t0) & (at < t0 + 4)
    print(f"   first 4 s: roll error max {np.max(np.abs(roll[w] - droll[w])):.1f} deg, pitch error max {np.max(np.abs(pitch[w] - dpitch[w])):.1f} deg")
