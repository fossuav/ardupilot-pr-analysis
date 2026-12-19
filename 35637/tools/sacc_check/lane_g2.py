"""For each change of primary (bit 8 on): the kinematic acceleration from the old lane's velocity change over the
second around it (robust to single-step resets), and whether the new lane tracked GPS better than the old one over
the 3 s after the change."""
import collections, math, pickle, sys, numpy as np
D, ARM = sys.argv[1], sys.argv[2]
logs = [l.strip() for l in open('list.txt') if l.strip()]
res = collections.defaultdict(collections.Counter)
for i, log in enumerate(logs):
    try:
        r = pickle.load(open('%s/%04d-%s.pkl' % (D, i, ARM), 'rb'))
        roff = pickle.load(open('%s/%04d-off.pkl' % (D, i), 'rb'))
    except FileNotFoundError:
        continue
    x4 = r.get('XKF4') or []
    x1 = np.array(r.get('XKF1') or [])
    g = sorted((q[0], q[3] * math.cos(math.radians(q[4])), q[3] * math.sin(math.radians(q[4]))) for q in roff.get('GPS', []) if q[1] == 0 and q[2] >= 3)
    if not x4 or len(x1) < 10 or len(g) < 20:
        continue
    gt = np.array([q[0] for q in g]) * 1e-6; gn = np.array([q[1] for q in g]); ge = np.array([q[2] for q in g])
    kind = 'acro' if ('/AutoAcro/' in log or 'SmallFastDronev1' in log) else 'other'
    lanes = {c: x1[x1[:, 1] == c] for c in set(x1[:, 1].astype(int))}
    c0 = [x for x in x4 if x[1] == x4[0][1]]
    for a, b in zip(c0, c0[1:]):
        if a[6] == b[6]:
            continue
        ts = b[0] * 1e-6
        old, new = lanes.get(100 + int(a[6])), lanes.get(100 + int(b[6]))
        if old is None or new is None or len(old) < 10:
            continue
        to = old[:, 0] * 1e-6
        v1 = np.array([np.interp(ts - 0.5, to, old[:, k]) for k in (2, 3, 4)])
        v2 = np.array([np.interp(ts + 0.5, to, old[:, k]) for k in (2, 3, 4)])
        acc = np.linalg.norm(v2 - v1) / 9.80665
        band = '>2g' if acc > 2 else ('1-2g' if acc > 1 else '<1g')
        def err(l):
            t = l[:, 0] * 1e-6; m = (t > ts) & (t < ts + 3) & (t > gt[0]) & (t < gt[-1])
            if m.sum() < 3:
                return None
            return float(np.sqrt(np.mean((l[m, 2] - np.interp(t[m], gt, gn)) ** 2 + (l[m, 3] - np.interp(t[m], gt, ge)) ** 2)))
        eo, en = err(old), err(new)
        res[(kind, band)]['n'] += 1
        if eo is not None and en is not None:
            res[(kind, band)]['better' if en < eo * 0.95 else ('worse' if en > eo * 1.05 else 'same')] += 1
for kind in ('acro', 'other'):
    for band in ('<1g', '1-2g', '>2g'):
        c = res[(kind, band)]
        print('%-5s %-4s changes %4d: new lane closer to GPS over the next 3 s %4d, further %4d, within 5%% %4d' % (kind, band, c['n'], c['better'], c['worse'], c['same']))
