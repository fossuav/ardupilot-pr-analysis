#!/usr/bin/env python3
"""EKF core 0 velocity from several logs against GPS, on a common time grid.

usage: vel_compare.py T0 T1 STEP LABEL=LOG:CORE [LABEL=LOG:CORE ...]
The first log also supplies GPS (instance 0) and XKF4 SV/SP of each.
"""
import math
import sys
from pymavlink import mavutil


def load(path, core):
    m = mavutil.mavlink_connection(path)
    v, k4, gps = [], [], []
    while True:
        r = m.recv_match(type=['XKF1', 'XKF4', 'GPS'])
        if r is None:
            break
        t = r.TimeUS * 1e-6
        k = r.get_type()
        if k == 'GPS':
            if r.I == 0:
                cr = math.radians(r.GCrs)
                gps.append((t, r.Spd * math.cos(cr), r.Spd * math.sin(cr), r.VZ))
        elif r.C == core:
            if k == 'XKF1':
                v.append((t, r.VN, r.VE, r.VD, -r.PD, r.PN, r.PE))
            else:
                k4.append((t, r.SV, r.SP))
    return v, k4, gps


def at(rows, t):
    best = min(rows, key=lambda r: abs(r[0] - t)) if rows else None
    return best


t0, t1, step = map(float, sys.argv[1:4])
runs = []
gps = None
for spec in sys.argv[4:]:
    label, rest = spec.split('=')
    path, core = rest.rsplit(':', 1)
    v, k4, g = load(path, int(core))
    if gps is None:
        gps = g
    runs.append((label, v, k4))
hdr = f'{"t":>7} | {"GPS N":>6} {"E":>6} {"D":>6} |' + ''.join(f' {lab:>22} |' for lab, _, _ in runs)
print(hdr)
print(f'{"":>7} | {"":>20} |' + ''.join(f' {"VN    VE    VD  SV  SP":>22} |' for _ in runs))
t = t0
while t <= t1:
    g = at(gps, t)
    line = f'{t:7.1f} | {g[1]:6.1f} {g[2]:6.1f} {g[3]:6.1f} |'
    for lab, v, k4 in runs:
        a = at(v, t)
        s = at(k4, t)
        line += f' {a[1]:5.1f} {a[2]:5.1f} {a[3]:5.1f} {s[1]:4.2f} {s[2]:4.2f}|'.rjust(24)
    print(line)
    t += step
