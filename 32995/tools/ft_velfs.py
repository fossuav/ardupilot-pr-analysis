"""EKF velocity against GPS around an EKF failsafe, with yaw, clipping and receiver accuracy.

usage: python3 ft_velfs.py LOG.pkl FROM TO [STEP]
"""
import pickle
import sys

import numpy as np

d = pickle.load(open(sys.argv[1], 'rb'))
a, b = float(sys.argv[2]), float(sys.argv[3])
step = float(sys.argv[4]) if len(sys.argv) > 4 else 0.2


def sel(msg, k=None, v=None):
    m = d[msg]
    i = np.ones(len(m['t']), bool) if k is None else (m[k] == v)
    return {f: x[i] for f, x in m.items() if isinstance(x, np.ndarray)}


def at(m, f, t):
    return np.interp(t, m['t'], m[f])


def wrap(x):
    return (x + 180.0) % 360.0 - 180.0


x1, x3, x4 = sel('XKF1', 'C', 0), sel('XKF3', 'C', 0), sel('XKF4', 'C', 0)
gps, gpa = sel('GPS', 'I', 0), sel('GPA', 'I', 0)
vibe = sel('VIBE', 'IMU', 0)
att, ctun = d['ATT'], d['CTUN']
gvn = gps['Spd'] * np.cos(np.radians(gps['GCrs']))
gve = gps['Spd'] * np.sin(np.radians(gps['GCrs']))
gps['VN'], gps['VE'] = gvn, gve
yaw_u = np.degrees(np.unwrap(np.radians(x1['Yaw'])))
x1['Yu'] = yaw_u
print(f'{"t":>6} {"Roll":>6} {"Pit":>6} {"ekfY":>6} {"GCrs":>6} {"Y-C":>6} {"Spd":>5} {"ekfVN":>6} {"gpsVN":>6} '
      f'{"ekfVE":>6} {"gpsVE":>6} {"IVN":>5} {"IVE":>5} {"SV":>5} {"SM":>5} {"SAcc":>5} {"ThO":>5} {"Clip":>5} {"VibX":>5} {"VibZ":>5}')
for t in np.arange(a, b + 1e-6, step):
    y = at(x1, 'Yu', t) % 360.0
    c = at(gps, 'GCrs', t)
    print(f'{t:6.1f} {at(att, "Roll", t):6.0f} {at(att, "Pitch", t):6.0f} {y:6.0f} {c:6.0f} {wrap(y - c):6.0f} '
          f'{at(gps, "Spd", t):5.1f} {at(x1, "VN", t):6.1f} {at(gps, "VN", t):6.1f} {at(x1, "VE", t):6.1f} '
          f'{at(gps, "VE", t):6.1f} {at(x3, "IVN", t):5.1f} {at(x3, "IVE", t):5.1f} {at(x4, "SV", t):5.2f} '
          f'{at(x4, "SM", t):5.2f} {at(gpa, "SAcc", t):5.2f} {at(ctun, "ThO", t):5.2f} {at(vibe, "Clip", t):5.0f} '
          f'{at(vibe, "VibeX", t):5.1f} {at(vibe, "VibeZ", t):5.1f}')
