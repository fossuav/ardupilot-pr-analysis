#!/usr/bin/env python3
'''Compare the re-run cores (C >= 100) of two Replay outputs of the same log:
where they first differ and by how much, per core, and the EKF messages each
printed.

usage: ab_compare.py BASE.BIN VARIANT.BIN [BASE_STDOUT VARIANT_STDOUT]
'''
import sys
from collections import defaultdict

from pymavlink import mavutil


def load(path):
    mlog = mavutil.mavlink_connection(path, robust_parsing=True)
    rows = defaultdict(dict)
    t0 = None
    while True:
        m = mlog.recv_match(type=['XKF1', 'XKFA', 'XKF4'])
        if m is None:
            break
        if t0 is None:
            t0 = m.TimeUS
        if m.C < 100:
            continue
        rows[m.get_type()][(m.TimeUS, m.C)] = m
    return rows, t0


base, t0 = load(sys.argv[1])
var, _ = load(sys.argv[2])
fields = {'XKF1': ('VN', 'VE', 'VD', 'PN', 'PE', 'PD', 'Yaw'),
          'XKFA': ('HAgl', 'VAgl', 'Bias'),
          'XKF4': ('SS', 'TS', 'AID')}
same = True
for mt, fl in fields.items():
    per = defaultdict(lambda: {'first': None, 'max': defaultdict(float), 'n': 0})
    for key, a in base[mt].items():
        b = var[mt].get(key)
        if b is None:
            continue
        c = key[1] - 100
        per[c]['n'] += 1
        for f in fl:
            dv = abs(getattr(a, f) - getattr(b, f))
            if f == 'Yaw':
                dv = abs((getattr(a, f) - getattr(b, f) + 180.0) % 360.0 - 180.0)
            if dv > 1e-6:
                if per[c]['first'] is None or key[0] < per[c]['first']:
                    per[c]['first'] = key[0]
                per[c]['max'][f] = max(per[c]['max'][f], dv)
    for c in sorted(per):
        p = per[c]
        if p['first'] is None:
            print("  %s core %d: identical (%d rows)" % (mt, c, p['n']))
        else:
            same = False
            print("  %s core %d: first differs at %.2f s, max %s" % (
                mt, c, (p['first'] - t0) * 1e-6,
                ", ".join("%s %.3g" % (f, v) for f, v in p['max'].items())))
if len(sys.argv) > 4:
    msgs = []
    for path in sys.argv[3:5]:
        with open(path) as f:
            msgs.append([ln.strip() for ln in f if ln.startswith('TOGCS: EKF3')])
    if msgs[0] != msgs[1]:
        same = False
        print("  EKF3 messages: base %d, variant %d" % (len(msgs[0]), len(msgs[1])))
        for ln in sorted(set(msgs[1]) - set(msgs[0])):
            print("    only in variant: %s" % ln)
        for ln in sorted(set(msgs[0]) - set(msgs[1])):
            print("    only in base: %s" % ln)
print("  RESULT: %s" % ("identical" if same else "DIFFERS"))
