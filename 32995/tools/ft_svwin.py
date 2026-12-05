"""Windows where XKF4.SV >= 1.6 (twice FS_EKF_THRESH 0.8) per core in a Replay output, with peak.

usage: python3 ft_svwin.py REPLAY.BIN
"""
import sys
from collections import defaultdict
from pymavlink import mavutil
m = mavutil.mavlink_connection(sys.argv[1], zero_time_base=False)
t0 = None
rows = defaultdict(list)
while True:
    x = m.recv_match(type=['XKF4', 'PARM'])
    if x is None:
        break
    if t0 is None:
        t0 = x.TimeUS
    if x.get_type() == 'XKF4':
        rows[x.C].append(((x.TimeUS - t0) * 1e-6, x.SV))
for c in sorted(rows):
    out, start, peak = [], None, 0
    for t, sv in rows[c]:
        if sv >= 1.6:
            start = t if start is None else start
            peak = max(peak, sv)
        elif start is not None:
            out.append(f'{start:.1f}-{t:.1f} s (peak {peak:.2f})')
            start, peak = None, 0
    print(f'C{c}: ' + ('; '.join(out) if out else 'none'))
