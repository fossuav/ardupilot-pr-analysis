"""How often the high-g gate is open in steady flight, judged by the GPS alone: GPS steps
whose GPS-measured horizontal and vertical acceleration stayed under STEADY_MSS over the
previous STEADY_S seconds, against all steps, for 0.6 s and 1.2 s at the 1 m/s gate."""
import collections, concurrent.futures, os, sys
import numpy as np
D = os.environ.get('FORENSIC_DIR', '.')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'forensic'))
import lagfit as L
from gate_share import SER, uid
STEADY_MSS = float(os.environ.get("STEADY_MSS", "1.0"))
STEADY_S = 4.0
TAUS = (0.6, 1.2)

def one(label):
    kind, name = label.split(':')
    L.D = D + ('/acro/out' if kind == 'acro' else '/lag')
    rows = L.analyse([name])
    if not rows:
        return label, None
    r = rows[0]
    ti, vi, tg, vg = r['ti'], r['vi'], r['tg'], r['vg']
    # GPS acceleration over 1 s
    ag = np.zeros((len(tg), 3))
    for j in range(3):
        ag[:, j] = np.gradient(np.convolve(vg[:, j], np.ones(5) / 5, mode='same'), tg)
    ah = np.hypot(ag[:, 0], ag[:, 1])
    bad = (ah > STEADY_MSS) | (np.abs(ag[:, 2]) > STEADY_MSS)
    steady = np.ones(len(tg), bool)
    last_bad = -1e9
    for k in range(len(tg)):
        if bad[k]:
            last_bad = tg[k]
        steady[k] = (tg[k] - last_bad) > STEADY_S
    dv = np.diff(vi, axis=0)
    dt = np.diff(ti)
    out = {'steady': int(steady.sum()), 'all': len(tg)}
    for tau in TAUS:
        e = np.zeros(3)
        es = np.zeros((len(dv), 3))
        for k in range(len(dv)):
            leak = min(max(dt[k] / tau, 0.0), 1.0)
            e = e * (1 - leak) + dv[k]
            es[k] = e
        idx = np.clip(np.searchsorted(ti[1:], tg), 0, len(es) - 1)
        eg = es[idx]
        op = (np.hypot(eg[:, 0], eg[:, 1]) > 1.0) | (np.abs(eg[:, 2]) > 1.0)
        out[tau] = (int(op.sum()), int((op & steady).sum()))
    return label, out

if __name__ == '__main__':
    labels = sorted({f.rsplit('-', 1)[0].replace('_', ':', 1) for f in os.listdir(D + '/ab/out') if f.endswith('-off.npz')})
    agg = collections.defaultdict(lambda: collections.defaultdict(int))
    with concurrent.futures.ProcessPoolExecutor(6) as ex:
        for label, out in ex.map(one, labels):
            if not out:
                continue
            s = SER.get(uid.get(label, ''), '?')
            agg[s]['steady'] += out['steady']
            agg[s]['all'] += out['all']
            for tau in TAUS:
                agg[s][(tau, 'all')] += out[tau][0]
                agg[s][(tau, 'steady')] += out[tau][1]
    print('%-14s %12s %16s %16s' % ('', 'steady share', 'open 0.6 s all/steady', 'open 1.2 s all/steady'))
    for s in ('Mamba-0035', 'Mamba-001F', 'SFDv1', 'TBS_LUCID_H7', 'RPI_UAVFC'):
        a = agg[s]
        if not a['all']:
            continue
        cells = ['%7.1f%% /%6.1f%%' % (100.0 * a[(t, 'all')] / a['all'], 100.0 * a[(t, 'steady')] / max(a['steady'], 1)) for t in TAUS]
        print('%-14s %11.1f%% %s' % (s, 100.0 * a['steady'] / a['all'], ' '.join('%18s' % c for c in cells)))
