"""EKF velocity against GPS per log, off and on, over the samples where both arms are within 5 m/s of the
GPS on core 100 (outside crashes and divergence), and the share of samples outside that."""
import math, pickle, collections, numpy as np
import sys
D = sys.argv[1] if len(sys.argv) > 1 else 'ab'
logs = [l.strip() for l in open('list.txt') if l.strip()]
res = []
for i, log in enumerate(logs):
    try:
        off = pickle.load(open(D + '/%04d-off.pkl' % i, 'rb')); on = pickle.load(open(D + '/%04d-on.pkl' % i, 'rb'))
    except FileNotFoundError:
        continue
    g = sorted((r[0], r[3] * math.cos(math.radians(r[4])), r[3] * math.sin(math.radians(r[4]))) for r in off.get('GPS', []) if r[1] == 0 and r[2] >= 3)
    if len(g) < 50 or not off.get('XKF1') or not on.get('XKF1'):
        continue
    gt = np.array([x[0] for x in g]); gn = np.array([x[1] for x in g]); ge = np.array([x[2] for x in g])
    errs = {}
    for arm, r in (('off', off), ('on', on)):
        a = np.array([x for x in r['XKF1'] if x[1] == 100])
        if len(a) < 50:
            break
        ok = (a[:, 0] > gt[0]) & (a[:, 0] < gt[-1])
        errs[arm] = {t: e for t, e in zip(a[ok, 0], np.hypot(a[ok, 2] - np.interp(a[ok, 0], gt, gn), a[ok, 3] - np.interp(a[ok, 0], gt, ge)))}
    if len(errs) < 2:
        continue
    common = sorted(set(errs['off']) & set(errs['on']))
    eo = np.array([errs['off'][t] for t in common]); en = np.array([errs['on'][t] for t in common])
    calm = (eo < 5) & (en < 5)
    if calm.sum() < 50:
        continue
    res.append((log.split('/fleet/')[-1], float(np.sqrt(np.mean(eo[calm] ** 2))), float(np.sqrt(np.mean(en[calm] ** 2))), 1 - calm.mean()))
d = np.array([r[2] - r[1] for r in res]); rel = np.array([(r[2] - r[1]) / max(r[1], 1e-3) for r in res])
print('logs %d: calm-flight rms velocity error vs GPS, on minus off: median %+.4f, worse by >2%% and 0.02 m/s on %d, better on %d, same (|d|<0.001) on %d' %
      (len(res), np.median(d), int(((rel > 0.02) & (d > 0.02)).sum()), int(((rel < -0.02) & (d < -0.02)).sum()), int((abs(d) < 0.001).sum())))
print('summed rms off %.2f on %.2f' % (sum(r[1] for r in res), sum(r[2] for r in res)))
print('worse:')
for r in sorted(res, key=lambda r: -(r[2] - r[1]))[:12]:
    print('   %.3f -> %.3f  (%.0f%% of samples outside 5 m/s)  %s' % (r[1], r[2], 100 * r[3], r[0]))
print('better:')
for r in sorted(res, key=lambda r: (r[2] - r[1]))[:8]:
    print('   %.3f -> %.3f  (%.0f%% outside)  %s' % (r[1], r[2], 100 * r[3], r[0]))
