"""The last seconds of a log at a fixed step: attitude, height, speed, throttle, outputs,
pack, board voltage, IMU peak acceleration and rates, ESC RPM.

usage: python3 ft_tail.py LOG.bin FROM [STEP]   (times as log_extract.py: seconds from the first message)
"""
import sys
from collections import defaultdict

import numpy as np
from pymavlink import DFReader

WANT = {'ATT', 'CTUN', 'BAT', 'RCOU', 'POWR', 'IMU', 'GPS', 'BARO', 'ESC', 'TECS', 'MODE', 'RCIN', 'AETR', 'VIBE'}
log = DFReader.DFReader_binary(sys.argv[1], zero_time_base=False)
t_from = float(sys.argv[2])
step = float(sys.argv[3]) if len(sys.argv) > 3 else 0.25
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
    if t < t_from - 1:
        continue
    rows[name].append((t, m.to_dict()))
end = max(r[-1][0] for r in rows.values() if r)
print(f'last sample at {end:.3f} s')


def last(name, t, f, cond=None):
    v = None
    for tt, d in rows[name]:
        if tt > t:
            break
        if cond and not cond(d):
            continue
        v = d.get(f)
    return v


def win_max(name, a, b, f, cond=None):
    v = [abs(d[f]) for tt, d in rows[name] if a <= tt < b and (cond is None or cond(d))]
    return max(v) if v else float('nan')


print(f'{"t":>8} {"Roll":>6} {"Pitch":>6} {"Yaw":>5} {"BAlt":>6} {"GSpd":>5} {"ThO":>5} {"C1":>5} {"C2":>5} {"C3":>5} {"C4":>5} '
      f'{"Volt":>6} {"Curr":>6} {"Vcc":>5} {"|acc|max":>8} {"|gyr|max":>8} {"RPM0":>6} {"RPM1":>6}')
imu0 = lambda d: d.get('I', 0) == 0
for t in np.arange(t_from, end + step, step):
    acc = [np.sqrt(d['AccX'] ** 2 + d['AccY'] ** 2 + d['AccZ'] ** 2) for tt, d in rows['IMU'] if t - step <= tt < t and imu0(d)]
    gyr = [np.degrees(np.sqrt(d['GyrX'] ** 2 + d['GyrY'] ** 2 + d['GyrZ'] ** 2)) for tt, d in rows['IMU'] if t - step <= tt < t and imu0(d)]
    f = lambda x, w=6, p=1: f'{x:{w}.{p}f}' if x is not None else ' ' * (w - 1) + '-'
    print(f'{t:8.2f} {f(last("ATT", t, "Roll"))} {f(last("ATT", t, "Pitch"))} {f(last("ATT", t, "Yaw"), 5, 0)} '
          f'{f(last("BARO", t, "Alt", imu0))} {f(last("GPS", t, "Spd"), 5)} {f(last("CTUN", t, "ThO") if rows["CTUN"] else last("TECS", t, "th"), 5, 2)} '
          f'{f(last("RCOU", t, "C1"), 5, 0)} {f(last("RCOU", t, "C2"), 5, 0)} {f(last("RCOU", t, "C3"), 5, 0)} {f(last("RCOU", t, "C4"), 5, 0)} '
          f'{f(last("BAT", t, "Volt"), 6, 2)} {f(last("BAT", t, "Curr"), 6, 1)} {f(last("POWR", t, "Vcc"), 5, 2)} '
          f'{f(max(acc) if acc else None, 8, 1)} {f(max(gyr) if gyr else None, 8, 0)} '
          f'{f(last("ESC", t, "RPM", lambda d: d["Instance"] == 0), 6, 0)} {f(last("ESC", t, "RPM", lambda d: d["Instance"] == 1), 6, 0)}')
