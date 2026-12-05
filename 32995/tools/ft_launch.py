"""A Plane launch at a fixed step: demanded and achieved roll/pitch (ATT), the EKF's own
attitude (XKF1 core 0) and the secondary AHRS (AHR2), both elevons and the motor, TECS
pitch demand, baro height, GPS speed and the IMU's peak acceleration.

usage: python3 ft_launch.py LOG.bin FROM TO [STEP]
"""
import sys
from collections import defaultdict

import numpy as np
from pymavlink import DFReader

WANT = {'ATT', 'XKF1', 'AHR2', 'RCOU', 'TECS', 'BARO', 'GPS', 'IMU', 'RATE', 'CTUN', 'NTUN'}
log = DFReader.DFReader_binary(sys.argv[1], zero_time_base=False)
a, b = float(sys.argv[2]), float(sys.argv[3])
step = float(sys.argv[4]) if len(sys.argv) > 4 else 0.1
rows = defaultdict(list)
t0 = None
while True:
    m = log.recv_msg()
    if m is None:
        break
    if t0 is None and hasattr(m, 'TimeUS'):
        t0 = m.TimeUS
    name = m.get_type()
    if name not in WANT or not hasattr(m, 'TimeUS'):
        continue
    t = (m.TimeUS - t0) * 1e-6
    if t < a - 1 or t > b + 1:
        continue
    d = m.to_dict()
    if name == 'XKF1' and d.get('C', 0) != 0:
        continue
    if name in ('IMU', 'BARO', 'GPS') and d.get('I', 0) != 0:
        continue
    rows[name].append((t, d))


def last(name, t, f):
    v = None
    for tt, d in rows[name]:
        if tt > t:
            break
        v = d.get(f)
    return v


def fmt(x, w=6, p=0):
    return f'{x:{w}.{p}f}' if x is not None else ' ' * (w - 1) + '-'


print(f'{"t":>7} {"DesR":>5} {"Roll":>5} {"DesP":>5} {"Pitch":>5} {"ekfR":>5} {"ekfP":>5} {"ah2R":>5} {"ah2P":>5} '
      f'{"PDes":>5} {"P":>5} {"POut":>5} {"Mot":>5} {"ElL3":>5} {"ElR5":>5} {"BAlt":>5} {"Spd":>5} {"acc":>5}')
for t in np.arange(a, b + 1e-9, step):
    acc = [np.sqrt(d['AccX'] ** 2 + d['AccY'] ** 2 + d['AccZ'] ** 2) for tt, d in rows['IMU'] if t - step <= tt < t]
    print(f'{t:7.2f} {fmt(last("ATT", t, "DesRoll"), 5)} {fmt(last("ATT", t, "Roll"), 5)} {fmt(last("ATT", t, "DesPitch"), 5)} '
          f'{fmt(last("ATT", t, "Pitch"), 5)} {fmt(last("XKF1", t, "Roll"), 5)} {fmt(last("XKF1", t, "Pitch"), 5)} '
          f'{fmt(last("AHR2", t, "Roll"), 5)} {fmt(last("AHR2", t, "Pitch"), 5)} '
          f'{fmt(last("RATE", t, "PDes"), 5)} {fmt(last("RATE", t, "P"), 5)} {fmt(last("RATE", t, "POut"), 5, 2)} '
          f'{fmt(last("RCOU", t, "C1"), 5)} {fmt(last("RCOU", t, "C3"), 5)} {fmt(last("RCOU", t, "C5"), 5)} '
          f'{fmt(last("BARO", t, "Alt"), 5, 1)} {fmt(last("GPS", t, "Spd"), 5, 1)} {fmt(max(acc) if acc else None, 5, 1)}')
