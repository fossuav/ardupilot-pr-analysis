# compare the EKF3 outputs of two Replay runs of the same log (cores logged as C >= 100)
import sys, math
from pymavlink import mavutil

TYPES = {
    'XKF1': ['Roll', 'Pitch', 'Yaw', 'VN', 'VE', 'VD', 'PN', 'PE', 'PD', 'GX', 'GY', 'GZ'],
    'XKF2': ['AX', 'AY', 'AZ', 'VWN', 'VWE', 'MN', 'ME', 'MD', 'MX', 'MY', 'MZ'],
    'XKF3': ['IVN', 'IVE', 'IVD', 'IPN', 'IPE', 'IPD', 'IMX', 'IMY', 'IMZ', 'IYAW'],
    'XKF4': ['SV', 'SP', 'SH', 'SM', 'SVT'],
    'XKV1': ['V%02d' % i for i in range(12)],
    'XKV2': ['V%02d' % i for i in range(12)],
}

def load(path):
    out = {}
    m = mavutil.mavlink_connection(path)
    while True:
        x = m.recv_match(type=list(TYPES))
        if x is None:
            break
        c = getattr(x, 'C', 0)
        if c < 100:
            continue
        d = x.to_dict()
        out[(x.get_type(), c, x.TimeUS)] = [d.get(f, float('nan')) for f in TYPES[x.get_type()]]
    return out

a, b = load(sys.argv[1]), load(sys.argv[2])
keys = sorted(set(a) & set(b), key=lambda k: k[2])
print('%d records in A, %d in B, %d matched' % (len(a), len(b), len(keys)))
if not keys:
    sys.exit(1)
t0, t1 = keys[0][2], keys[-1][2]
worst = {}
for k in keys:
    typ = k[0]
    third = min(2, int(3 * (k[2] - t0) / max(1, t1 - t0)))
    for i, f in enumerate(TYPES[typ]):
        va, vb = a[k][i], b[k][i]
        if va is None or vb is None or (isinstance(va, float) and math.isnan(va)):
            continue
        e = worst.setdefault((typ, f), [0.0, 0.0, [0.0, 0.0, 0.0]])
        d = abs(va - vb)
        e[0] = max(e[0], d)
        e[1] = max(e[1], abs(va))
        if typ.startswith('XKV'):
            # variances: relative difference per sample
            r = d / max(abs(va), abs(vb), 1e-30)
            e[2][third] = max(e[2][third], r)
        else:
            e[2][third] = max(e[2][third], d)
print('%-10s %12s %12s   %s' % ('field', 'max |A-B|', 'max |A|', 'max diff by third of the log (XKV: relative)'))
for (typ, f), (d, s, thirds) in sorted(worst.items()):
    print('%-10s %12.4g %12.4g   %s' % (typ + '.' + f, d, s, ' '.join('%10.3g' % x for x in thirds)))
