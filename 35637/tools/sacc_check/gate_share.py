"""Share of armed GPS steps on which the high-g gate is open, per quad, for each
time constant and threshold, from the IMU velocity the instrumented Replay printed."""
import collections, concurrent.futures, os, sys
import numpy as np
D = os.environ.get('FORENSIC_DIR', '.')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'forensic'))
import lagfit as L
uid = {l.split(' ', 1)[0]: l.split(' ', 1)[1].strip() for l in open(D + '/corr/uid.txt')}
SER = {'MambaH743v4 0035003E3230510B36353631': 'Mamba-0035', 'MambaH743v4 001F00393230510736353631': 'Mamba-001F',
       'TBS_LUCID_H7 003E00263433510234303639': 'TBS_LUCID_H7', 'SmallFastDronev1 002200383233511636343932': 'SFDv1',
       'RPI_UAVFC 99F517D8F49B1417BF1AA911': 'RPI_UAVFC'}
TAUS = (0.3, 0.6, 1.2)
GATES = (0.5, 1.0, 2.0)

def one(label):
    kind, name = label.split(':')
    L.D = D + ('/acro/out' if kind == 'acro' else '/lag')
    rows = L.analyse([name])
    if not rows:
        return label, None
    r = rows[0]
    ti, vi, tg = r['ti'], r['vi'], r['tg']
    dv = np.diff(vi, axis=0)
    dt = np.diff(ti)
    out = {}
    for tau in TAUS:
        e = np.zeros(3)
        es = np.zeros((len(dv), 3))
        for k in range(len(dv)):
            leak = min(max(dt[k] / tau, 0.0), 1.0)
            e = e * (1 - leak) + dv[k]
            es[k] = e
        idx = np.clip(np.searchsorted(ti[1:], tg), 0, len(es) - 1)
        eg = es[idx]
        hx = np.hypot(eg[:, 0], eg[:, 1])
        for g in GATES:
            out[(tau, g)] = (int(((hx > g) | (np.abs(eg[:, 2]) > g)).sum()), len(tg))
    return label, out

if __name__ == '__main__':
    import os
    labels = sorted({f.rsplit('-', 1)[0].replace('_', ':', 1) for f in os.listdir(D + '/ab/out') if f.endswith('-off.npz')})
    agg = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    with concurrent.futures.ProcessPoolExecutor(6) as ex:
        for label, out in ex.map(one, labels):
            if not out:
                continue
            s = SER.get(uid.get(label, ''), '?')
            for k, (n, m) in out.items():
                agg[s][k][0] += n
                agg[s][k][1] += m
    cols = [(0.3, 1.0), (0.6, 1.0), (1.2, 1.0), (0.6, 0.5), (0.6, 2.0)]
    print('%-14s' % 'gate open, %' + ''.join('%14s' % ('%.1f s, %.1f m/s' % c) for c in cols))
    for s in ('Mamba-0035', 'Mamba-001F', 'SFDv1', 'TBS_LUCID_H7', 'RPI_UAVFC'):
        print('%-14s' % s + ''.join('%14.1f' % (100.0 * agg[s][c][0] / max(agg[s][c][1], 1)) for c in cols))
