"""Compare corpus_ab.py's off and on arms per log and over the corpus.

usage: corpus_score.py OUTDIR LIST [CSV]
"""
import bisect, collections, csv, math, os, pickle, re, sys
import numpy as np

OUT, LIST = sys.argv[1], sys.argv[2]
CSV = sys.argv[3] if len(sys.argv) > 3 else os.path.join(OUT, 'score.csv')
STEADY_MSS, STEADY_US = 0.5, 4000000


def load(i, arm):
    p = os.path.join(OUT, '%04d-%s.pkl' % (i, arm))
    return pickle.load(open(p, 'rb')) if os.path.exists(p) else None


def vehicle(msgs):
    for m in msgs:
        t = m.split(b'\0')[0].decode('ascii', 'replace') if isinstance(m, bytes) else str(m)
        for v in ('ArduCopter', 'ArduPlane', 'ArduRover', 'ArduSub', 'Blimp', 'AntennaTracker', 'ArduHeli', 'SmallFastDrone'):
            if t.startswith(v):
                return 'Copter' if v == 'SmallFastDrone' else v.replace('Ardu', '')
    return '?'


def norm(msg):
    msg = msg.replace('TOGCS: ', '')
    return re.sub(r'\d+(\.\d+)?', '#', msg)


def steady_mask(gps, times):
    pts = sorted((g[0], g[3] * math.cos(math.radians(g[4])), g[3] * math.sin(math.radians(g[4])), g[5])
                 for g in gps if g[1] == 0 and g[2] >= 3)
    unsteady = []
    for a, b in zip(pts, pts[1:]):
        dt = (b[0] - a[0]) * 1e-6
        if dt <= 0 or dt > 1.0:
            unsteady.append(b[0])
            continue
        if any(abs(b[k] - a[k]) > STEADY_MSS * dt for k in (1, 2, 3)):
            unsteady.append(b[0])
    if not pts:
        return np.zeros(len(times), bool)
    t0 = pts[0][0]
    res = np.zeros(len(times), bool)
    for j, t in enumerate(times):
        if t < t0 + STEADY_US:
            continue
        k = bisect.bisect_right(unsteady, t)
        res[j] = k == 0 or t - unsteady[k - 1] > STEADY_US
    return res


def gps_err(x1, gps):
    """rms horizontal velocity error of core 100 against a 3D-fix GPS, and the count."""
    g = sorted((r[0], r[3] * math.cos(math.radians(r[4])), r[3] * math.sin(math.radians(r[4]))) for r in gps
               if r[1] == 0 and r[2] >= 3)
    if len(g) < 10:
        return float('nan'), 0
    gt = np.array([r[0] for r in g]); gn = np.array([r[1] for r in g]); ge = np.array([r[2] for r in g])
    a = np.array([r for r in x1 if r[1] == 100])
    if len(a) < 10:
        return float('nan'), 0
    t = a[:, 0]
    ok = (t > gt[0]) & (t < gt[-1])
    if ok.sum() < 10:
        return float('nan'), 0
    en = a[ok, 2] - np.interp(t[ok], gt, gn)
    ee = a[ok, 3] - np.interp(t[ok], gt, ge)
    return float(np.sqrt(np.mean(en ** 2 + ee ** 2))), int(ok.sum())


logs = [l.strip() for l in open(LIST) if l.strip()]
rows = []
for i, log in enumerate(logs):
    off, on = load(i, 'off'), load(i, 'on')
    r = {'idx': i, 'log': log, 'group': log.split('/fleet/')[-1].split('/')[1] if '/fleet/' in log else '?'}
    if off is None or on is None:
        r['status'] = 'missing'
        rows.append(r)
        continue
    r['vehicle'] = vehicle(off.get('MSG', []))
    r['rc_off'], r['rc_on'] = off['rc'], on['rc']
    x4o, x4n = off.get('XKF4', []), on.get('XKF4', [])
    if not x4o or not x4n:
        r['status'] = 'no-xkf4'
        rows.append(r)
        continue
    r['status'] = 'ok'
    r['rej_off'] = sum(1 for x in x4o if x[2] >= 1)
    r['rej_on'] = sum(1 for x in x4n if x[2] >= 1)
    do = {(x[0], x[1]): x[2] for x in x4o}
    keys, lower, higher = [], 0, 0
    for x in x4n:
        k = (x[0], x[1])
        if k in do and x[2] != do[k]:
            keys.append(k[0])
            if x[2] < do[k]:
                lower += 1
            else:
                higher += 1
    def pi_changes(x4):
        c0 = [x for x in x4 if x[1] == x4[0][1]]
        return sum(1 for a, b in zip(c0, c0[1:]) if a[6] != b[6])
    r['pi_off'], r['pi_on'] = pi_changes(x4o), pi_changes(x4n)
    r['sv_rows'] = len(x4n)
    r['sv_lower'], r['sv_higher'] = lower, higher
    gps = off.get('GPS', [])
    if keys:
        st = steady_mask(gps, sorted(keys))
        r['sv_changed_steady'] = int(st.sum())
    else:
        r['sv_changed_steady'] = 0
    r['steady_rows'] = int(steady_mask(gps, [x[0] for x in x4o if x[1] == 100]).sum())
    # Replay prints lane switches it does not make; the primary in XKF4 is the measure
    co = collections.Counter(norm(m) for m in off['ekf'] if 'lane switch' not in m)
    cn = collections.Counter(norm(m) for m in on['ekf'] if 'lane switch' not in m)
    d = {k: cn[k] - co[k] for k in set(co) | set(cn) if cn[k] != co[k]}
    r['ekf_delta'] = ';'.join('%s:%+d' % (k, v) for k, v in sorted(d.items()))
    x1o = {(x[0], x[1]): x for x in off.get('XKF1', [])}
    dv = dp = 0.0
    for x in on.get('XKF1', []):
        y = x1o.get((x[0], x[1]))
        if y is None:
            continue
        dv = max(dv, math.hypot(x[2] - y[2], x[3] - y[3]), abs(x[4] - y[4]))
        dp = max(dp, math.hypot(x[5] - y[5], x[6] - y[6]), abs(x[7] - y[7]))
    r['max_dv'], r['max_dp'] = round(dv, 3), round(dp, 3)
    eo, n = gps_err(off.get('XKF1', []), gps)
    en, _ = gps_err(on.get('XKF1', []), gps)
    r['gpsverr_off'], r['gpsverr_on'], r['gps_n'] = round(eo, 4), round(en, 4), n
    rows.append(r)

cols = ['idx', 'group', 'vehicle', 'status', 'rc_off', 'rc_on', 'rej_off', 'rej_on', 'pi_off', 'pi_on', 'sv_rows', 'sv_lower', 'sv_higher',
        'sv_changed_steady', 'steady_rows', 'max_dv', 'max_dp', 'gpsverr_off', 'gpsverr_on', 'gps_n', 'ekf_delta', 'log']
with open(CSV, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
    w.writeheader()
    for r in rows:
        w.writerow(r)

ok = [r for r in rows if r.get('status') == 'ok']
print('logs %d, compared %d, statuses %s' % (len(rows), len(ok), dict(collections.Counter(r.get('status') for r in rows))))
print('rc differs on %d' % sum(1 for r in ok if r['rc_off'] != r['rc_on']))
moved = [r for r in ok if r['sv_lower'] or r['sv_higher']]
print('logs whose test ratio moved: %d' % len(moved))
byv = collections.defaultdict(lambda: collections.Counter())
for r in ok:
    c = byv[r['vehicle']]
    c['logs'] += 1
    c['moved'] += bool(r['sv_lower'] or r['sv_higher'])
    c['rej_off'] += r['rej_off']
    c['rej_on'] += r['rej_on']
    c['higher'] += r['sv_higher']
    c['steady_changed'] += r['sv_changed_steady']
    c['steady_rows'] += r['steady_rows']
    c['pi_off'] += r['pi_off']
    c['pi_on'] += r['pi_on']
    c['pi_more'] += r['pi_on'] > r['pi_off']
    c['pi_fewer'] += r['pi_on'] < r['pi_off']
for v, c in sorted(byv.items()):
    print('%-10s logs %4d moved %4d  rejected rows off %6d on %6d  primary changes off %4d on %4d (more on %d logs, fewer on %d)' %
          (v, c['logs'], c['moved'], c['rej_off'], c['rej_on'], c['pi_off'], c['pi_on'], c['pi_more'], c['pi_fewer']))
tot = collections.Counter()
for r in ok:
    for item in filter(None, r['ekf_delta'].split(';')):
        k, v = item.rsplit(':', 1)
        tot[k] += int(v)
print('EKF message change over the corpus:')
for k, v in sorted(tot.items(), key=lambda kv: -abs(kv[1])):
    print('   %+5d %s' % (v, k))
print('largest moves:')
for r in sorted(ok, key=lambda r: -r['max_dv'])[:12]:
    print('   dv %6.2f dp %7.2f  rej %4d -> %4d  gpsverr %.3f -> %.3f  higher %d  steady %d  %s %s' %
          (r['max_dv'], r['max_dp'], r['rej_off'], r['rej_on'], r['gpsverr_off'], r['gpsverr_on'], r['sv_higher'],
           r['sv_changed_steady'], r['vehicle'], r['log'].split('/fleet/')[-1]))
print('worse against GPS by 5% and 0.05 m/s or more:')
for r in ok:
    if r['gps_n'] and r['gpsverr_on'] > r['gpsverr_off'] * 1.05 and r['gpsverr_on'] - r['gpsverr_off'] >= 0.05:
        print('   %.3f -> %.3f  dv %.2f  %s %s' % (r['gpsverr_off'], r['gpsverr_on'], r['max_dv'], r['vehicle'],
                                                 r['log'].split('/fleet/')[-1]))
print('rejections up:')
for r in ok:
    if r['rej_on'] > r['rej_off']:
        print('   %d -> %d  %s %s' % (r['rej_off'], r['rej_on'], r['vehicle'], r['log'].split('/fleet/')[-1]))
print('primary changes up:')
for r in sorted(ok, key=lambda r: r['pi_off'] - r['pi_on']):
    if r['pi_on'] > r['pi_off']:
        print('   %d -> %d  rej %d -> %d  gpsverr %.3f -> %.3f  %s %s' % (r['pi_off'], r['pi_on'], r['rej_off'], r['rej_on'],
              r['gpsverr_off'], r['gpsverr_on'], r['vehicle'], r['log'].split('/fleet/')[-1]))
