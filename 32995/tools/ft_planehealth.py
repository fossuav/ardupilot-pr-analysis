"""RP2350 port health for a Plane log over armed windows: PM loop and load, logging and UART drops,
ESC telemetry, MCU temperature, output update rate and lowest free stack.

usage: python3 ft_planehealth.py LOG.bin FROM:TO[,...]
"""
import sys
from collections import defaultdict

import numpy as np
from pymavlink import DFReader

log = DFReader.DFReader_binary(sys.argv[1], zero_time_base=False)
segs = [tuple(float(x) for x in s.split(':')) for s in sys.argv[2].split(',')]
rows = defaultdict(list)
t0 = None
while True:
    m = log.recv_match(type=['PM', 'DSF', 'UART', 'ESC', 'MCU', 'RCOU', 'STAK', 'POWR'])
    if m is None:
        break
    if t0 is None:
        t0 = m.TimeUS
    rows[m.get_type()].append(((m.TimeUS - t0) * 1e-6, m.to_dict()))


def w(name, a, b):
    return [d for t, d in rows[name] if a <= t <= b]


for a, b in segs:
    print(f'=== {a:.0f}-{b:.0f} s')
    pm = w('PM', a, b)
    if pm:
        print(f'  PM: loop {min(d["LR"] for d in pm)}-{max(d["LR"] for d in pm)} Hz, long loops {sum(d["NLon"] for d in pm)} of '
              f'{sum(d["NL"] for d in pm)}, MaxT {max(d["MaxT"] for d in pm) / 1000:.2f} ms, load {min(d["Load"] for d in pm) / 10:.1f}-'
              f'{max(d["Load"] for d in pm) / 10:.1f}%, mem {min(d["Mem"] for d in pm)}-{max(d["Mem"] for d in pm)}, '
              f'InE {max(d["InE"] for d in pm)}, ErrL {max(d["ErrL"] for d in pm)}')
    ds = w('DSF', a, b)
    if ds:
        print(f'  logging: dropped {max(d["Dp"] for d in ds) - min(d["Dp"] for d in ds)}, free min {min(d["FMn"] for d in ds)} B')
    u = defaultdict(list)
    for d in w('UART', a, b):
        u[d['I']].append(d)
    for i, v in sorted(u.items()):
        print(f'  UART{i}: tx {np.mean([d["Tx"] for d in v]):.0f} B/s, rx {np.mean([d["Rx"] for d in v]):.0f} B/s, '
              f'rx dropped {max(d["RxDp"] for d in v) - min(d["RxDp"] for d in v)}')
    e = defaultdict(list)
    for d in w('ESC', a, b):
        e[d['Instance']].append(d)
    for i, v in sorted(e.items()):
        print(f'  ESC{i}: {len(v) / (b - a):.0f} Hz, RPM {min(d["RPM"] for d in v):.0f}-{max(d["RPM"] for d in v):.0f}, '
              f'Err mean {np.mean([d["Err"] for d in v]):.2f}% max {max(d["Err"] for d in v):.1f}%')
    rc = w('RCOU', a, b)
    if rc:
        c3 = np.array([d['C3'] for d in rc])
        c5 = np.array([d['C5'] for d in rc])
        print(f'  RCOU logged {len(rc) / (b - a):.0f} Hz; elevon 3 {c3.min():.0f}-{c3.max():.0f}, elevon 5 {c5.min():.0f}-{c5.max():.0f}')
    mc = w('MCU', a, b)
    if mc:
        print(f'  MCU {min(d["MTemp"] for d in mc):.1f}-{max(d["MTemp"] for d in mc):.1f} C')
low = {}
for t, d in rows['STAK']:
    k = d['Name']
    low[k] = min(low.get(k, (1 << 30, 0)), (d['Free'], d['Total']))
print('  stacks, lowest free:', ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in sorted(low.items(), key=lambda kv: kv[1][0])[:6]))
