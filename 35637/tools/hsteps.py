#!/usr/bin/env python3
"""EKF height steps in a Replay output's core 100: consecutive XKF1 records whose PD moved
more than 1 m beyond what their VD explains. usage: hsteps.py REPLAY.BIN"""
import sys
from pymavlink import DFReader
r = DFReader.DFReader_binary(sys.argv[1])
t0 = None
prev = None
while True:
    m = r.recv_match(type=['XKF1', 'MSG'])
    if m is None:
        break
    if t0 is None:
        t0 = m.TimeUS
    t = (m.TimeUS - t0) * 1e-6
    if m.get_type() == 'MSG':
        if 'Glitch' in m.Message:
            print("  %.2f MSG %s" % (t, m.Message))
        continue
    if m.C != 100:
        continue
    if prev is not None:
        dt = t - prev[0]
        if 0 < dt < 0.3:
            ex = (m.PD - prev[1]) - 0.5 * (m.VD + prev[2]) * dt
            if abs(ex) > 1.0:
                print("  %.2f step %+.2f m" % (t, -ex))
    prev = (t, m.PD, m.VD)
