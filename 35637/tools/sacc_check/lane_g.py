"""Changes of primary (XKF4.PI) in each arm, and the vehicle's kinematic acceleration from the EKF's
velocity around each change (0.5 s either side, the lane switched from), split at 1 g and 2 g."""
import collections, pickle, sys, numpy as np
D = sys.argv[1]
logs = [l.strip() for l in open('list.txt') if l.strip()]
agg = collections.defaultdict(collections.Counter)
acro = collections.defaultdict(collections.Counter)
for i, log in enumerate(logs):
    for arm in ('off', 'on'):
        try:
            r = pickle.load(open('%s/%04d-%s.pkl' % (D, i, arm), 'rb'))
        except FileNotFoundError:
            continue
        x4 = r.get('XKF4') or []
        x1 = np.array(r.get('XKF1') or [])
        if not x4 or len(x1) < 10:
            continue
        c0 = [x for x in x4 if x[1] == x4[0][1]]
        for a, b in zip(c0, c0[1:]):
            if a[6] == b[6]:
                continue
            core = 100 + int(a[6])
            v = x1[x1[:, 1] == core]
            if len(v) < 5:
                band = '?'
            else:
                t = v[:, 0] * 1e-6
                m = (t > b[0] * 1e-6 - 0.5) & (t < b[0] * 1e-6 + 0.5)
                if m.sum() < 3:
                    band = '?'
                else:
                    dv = np.diff(v[m][:, 2:5], axis=0); dt = np.diff(t[m])[:, None]
                    ok = dt[:, 0] > 0
                    acc = np.linalg.norm(dv[ok] / dt[ok], axis=1).max() / 9.80665 if ok.any() else 0
                    band = '>2g' if acc > 2 else ('1-2g' if acc > 1 else '<1g')
            agg[arm][band] += 1
            if '/AutoAcro/' in log or 'SmallFastDronev1' in log:
                acro[arm][band] += 1
for name, d in (('all logs', agg), ('AutoAcro and SFD logs', acro)):
    for arm in ('off', 'on'):
        c = d[arm]
        print('%-22s %-3s primary changes %5d: <1g %5d  1-2g %4d  >2g %4d  unknown %d' % (name, arm, sum(c.values()), c['<1g'], c['1-2g'], c['>2g'], c['?']))
