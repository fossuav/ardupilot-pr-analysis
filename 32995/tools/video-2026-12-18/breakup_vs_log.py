#!/usr/bin/env python3
"""Line the video's analog breakup score up with the flight log.

For each 1 s of log time: the video's worst chroma high-frequency score and lowest
saturation (video time = log time + OFFSET), with distance from home, height above
home, bank and pitch magnitude, the angle between the nose and the bearing back to
home, battery voltage and current, and the flight mode.

usage: breakup_vs_log.py SNOW.csv LOG.bin OFFSET T0 T1
"""
import math
import sys

import numpy as np
from pymavlink import mavutil

snow = np.genfromtxt(sys.argv[1], delimiter=',', names=True)
off, t0, t1 = float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
m = mavutil.mavlink_connection(sys.argv[2], robust_parsing=True)
first = None
home = None
pos, att, bat, mode = [], [], [], []
while True:
    r = m.recv_match(type=['POS', 'ATT', 'BAT', 'MODE', 'ORGN'])
    if r is None:
        break
    t = r.TimeUS * 1e-6
    if first is None:
        first = t
    t -= first
    k = r.get_type()
    if k == 'ORGN' and r.Type == 1:
        home = (r.Lat, r.Lng)
    elif k == 'POS':
        pos.append((t, r.Lat, r.Lng, r.RelHomeAlt))
    elif k == 'ATT':
        att.append((t, r.Roll, r.Pitch, r.Yaw))
    elif k == 'BAT':
        bat.append((t, r.Volt, r.Curr))
    elif k == 'MODE':
        mode.append((t, r.Mode))
pos, att, bat = np.array(pos), np.array(att), np.array(bat)
k = math.cos(math.radians(home[0]))
dn = (pos[:, 1] - home[0]) * 111320.0
de = (pos[:, 2] - home[1]) * 111320.0 * k
dist = np.hypot(dn, de)
brg_home = (np.degrees(np.arctan2(-de, -dn)) + 360) % 360   # bearing from the vehicle back to home


def mode_at(t):
    cur = None
    for tm, md in mode:
        if tm <= t:
            cur = md
    return cur


print(" log s   video  chf max  sat min   dist m  h m   bank  pitch  nose-to-home  volt  amp  mode")
for s in np.arange(t0, t1, 1.0):
    vi = (snow['t'] >= s + off) & (snow['t'] < s + off + 1)
    pi = (pos[:, 0] >= s) & (pos[:, 0] < s + 1)
    ai = (att[:, 0] >= s) & (att[:, 0] < s + 1)
    bi = (bat[:, 0] >= s) & (bat[:, 0] < s + 1)
    if not (vi.any() and pi.any() and ai.any()):
        continue
    rel = (att[ai, 3].mean() - brg_home[pi].mean() + 540) % 360 - 180
    print("%6.0f %7.0f %8.1f %8.1f %8.0f %5.0f %6.0f %6.0f %8.0f %10.1f %5.0f  %s" % (
        s, s + off, snow['chf'][vi].max(), snow['sat'][vi].min(), dist[pi].max(), pos[pi, 3].mean(),
        np.abs(att[ai, 1]).max(), np.abs(att[ai, 2]).max(), rel,
        bat[bi, 1].min() if bi.any() else float('nan'), bat[bi, 2].max() if bi.any() else float('nan'),
        mode_at(s)))
