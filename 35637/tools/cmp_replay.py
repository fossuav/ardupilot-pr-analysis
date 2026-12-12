#!/usr/bin/env python3
"""Compare the replayed EKF3 cores (C >= 100) of two Replay output logs.

Usage: cmp_replay.py <a.BIN> <b.BIN>

Prints how many XKF1-XKF4 records each holds and how many differ, with the
first difference. Used on 2026-12-12 to show 30dad5fa97 replays every log
identically to f95e0e7e35.
"""
import sys
from pymavlink import DFReader


def load(path):
    r = DFReader.DFReader_binary(path)
    out = []
    while True:
        m = r.recv_match(type=['XKF1', 'XKF2', 'XKF3', 'XKF4'])
        if m is None:
            break
        if m.C < 100:
            continue
        d = m.to_dict()
        d.pop('mavpackettype', None)
        out.append((m.get_type(), tuple(sorted(d.items()))))
    return out


a = load(sys.argv[1])
b = load(sys.argv[2])
diff = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
print("messages %u / %u, differing %u" % (len(a), len(b), len(diff)))
if diff:
    i = diff[0]
    da, db = dict(a[i][1]), dict(b[i][1])
    print("first:", a[i][0], da.get('TimeUS'), {k: (da[k], db[k]) for k in da if da[k] != db.get(k)})
