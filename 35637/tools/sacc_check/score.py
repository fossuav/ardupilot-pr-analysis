"""Score the four-arm A/B: rejections, logged test ratios, velocity against lag-shifted GPS, by airframe."""
import collections, math, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'forensic'))
import common as C
D = os.environ.get('FORENSIC_DIR', '.')
PASS = os.environ.get('AB_PASS', 'ab')  # as run.py
ARMS = ('off', 'b8', 'sg', 'sa')
uid = {l.split(' ', 1)[0]: l.split(' ', 1)[1].strip() for l in open(D + '/corr/uid.txt')}
SERIES = {'MambaH743v4 0035003E3230510B36353631': 'Mamba-0035 (analog)', 'MambaH743v4 001F00393230510736353631': 'Mamba-001F (digital)',
          'TBS_LUCID_H7 003E00263433510234303639': 'TBS_LUCID_H7', 'SmallFastDronev1 002200383233511636343932': 'SFD-O4',
          'RPI_UAVFC 99F517D8F49B1417BF1AA911': 'RP2350'}

def flightpath(label):
    kind, name = label.split(':')
    return (D + '/acro/logs/' + name + '.bin') if kind == 'acro' else (D + '/lag/' + name + '.bin')

def load(label, arm):
    p = os.path.join(D, PASS, 'out', '%s-%s.npz' % (label.replace(':', '_'), arm))
    return np.load(p, allow_pickle=True) if os.path.exists(p) else None

def gps(fl):
    rows = [g for g in fl['GPS'] if g.get('Status', 0) >= 3 and g.get('I', 0) == 0 and 'GCrs' in g]
    t = np.array([g['TimeUS'] for g in rows], float)
    vn = np.array([g['Spd'] * math.cos(math.radians(g['GCrs'])) for g in rows])
    ve = np.array([g['Spd'] * math.sin(math.radians(g['GCrs'])) for g in rows])
    return t, vn, ve

def vel_err(x1, core, gt, gvn, gve, lag_us, sel=None):
    r = x1[x1[:, 1] == core + 100]
    if len(r) == 0 or len(gt) < 10:
        return np.array([])
    t = r[:, 0] + lag_us
    ok = (t > gt[0]) & (t < gt[-1])
    if sel is not None:
        ok &= sel(r[:, 0])
    n = np.interp(t[ok], gt, gvn)
    e = np.interp(t[ok], gt, gve)
    return np.hypot(r[ok, 2] - n, r[ok, 3] - e)

labels = sorted({f.rsplit('-', 1)[0].replace('_', ':', 1) for f in os.listdir(os.path.join(D, PASS, 'out')) if f.endswith('.npz')})
agg = collections.defaultdict(lambda: collections.defaultdict(list))
perlog = []
for label in labels:
    runs = {a: load(label, a) for a in ARMS}
    if any(v is None for v in runs.values()):
        continue
    fl = C.flight(label.split(':')[1] if False else None, want=()) if False else None
    import replay_fleet as rf
    rf.WANT = ('GPS', 'EV', 'XKF1', 'XKF5')
    fl = rf.parse_bin(flightpath(label))
    arm_w = C.armed_windows(fl)
    gt, gvn, gve = gps(fl)
    series = SERIES.get(uid.get(label, ''), '?')
    # GPS core: the core with the most GPS velocity steps
    hg0 = runs['off']['hg']
    if len(hg0) == 0:
        continue
    cores = collections.Counter(int(c) for c, vo in zip(hg0[:, 1], hg0[:, 14]) if int(vo) & 1)
    if not cores:
        continue
    core = cores.most_common(1)[0][0]
    def armed(t):
        return np.array([C.in_windows(x, arm_w) for x in t])
    # best lag from the off arm
    x1off = runs['off']['x1']
    best = None
    for lag_ms in range(0, 401, 20):
        e = vel_err(x1off, core, gt, gvn, gve, lag_ms * 1000, sel=armed)
        if len(e) and (best is None or np.sqrt(np.mean(e ** 2)) < best[1]):
            best = (lag_ms, float(np.sqrt(np.mean(e ** 2))))
    if best is None:
        continue
    lag = best[0] * 1000
    # high g windows: the EKF's own acceleration in the off arm over 2 g
    r = x1off[x1off[:, 1] == core + 100]
    if len(r) > 10:
        acc = np.hypot(np.gradient(r[:, 2], r[:, 0] * 1e-6), np.gradient(r[:, 3], r[:, 0] * 1e-6)) / 9.80665
        hi_t = r[acc > 2.0, 0]
    else:
        hi_t = np.array([])
    def near_hi(t, w=1.0e6):
        if len(hi_t) == 0:
            return np.zeros(len(t), bool)
        i = np.searchsorted(hi_t, t - w)
        return (i < len(hi_t)) & (hi_t[np.minimum(i, len(hi_t) - 1)] <= t + w)
    row = dict(label=label, series=series, core=core, lag=best[0], hi_n=len(hi_t))
    v_off = {}
    for a in ARMS:
        hg = runs[a]['hg']
        m = (hg[:, 1] == core) & (hg[:, 14].astype(int) & 1 > 0)
        m &= armed(hg[:, 0])
        vtr = hg[m, 2]
        x4 = runs[a]['x4']
        x4c = x4[(x4[:, 1] == core + 100)] if len(x4) else x4
        x4c = x4c[armed(x4c[:, 0])] if len(x4c) else x4c
        e_all = vel_err(runs[a]['x1'], core, gt, gvn, gve, lag, sel=armed)
        e_hi = vel_err(runs[a]['x1'], core, gt, gvn, gve, lag, sel=lambda t: armed(t) & near_hi(t))
        glitch = float(np.mean((x4c[:, 3].astype(int) & (1 << 14)) > 0)) if len(x4c) else float('nan')
        row[a] = dict(n=int(m.sum()), rej=int((vtr >= 1).sum()), worst=float(vtr.max()) if len(vtr) else 0.0,
                      p99=float(np.percentile(vtr, 99)) if len(vtr) else 0.0,
                      sv_max=float(x4c[:, 2].max()) if len(x4c) else 0.0, sv_p99=float(np.percentile(x4c[:, 2], 99)) if len(x4c) else 0.0,
                      sv_over1=int((x4c[:, 2] >= 1).sum()) if len(x4c) else 0,
                      e2=float(np.sum(e_all ** 2)), en=len(e_all), e2h=float(np.sum(e_hi ** 2)), enh=len(e_hi),
                      ehi_p95=float(np.percentile(e_hi, 95)) if len(e_hi) else float('nan'), glitch=glitch,
                      ekf=collections.Counter(str(s) for s in runs[a]['ekf']))
    perlog.append(row)

print('%d logs scored' % len(perlog))
for series in ['Mamba-0035 (analog)', 'Mamba-001F (digital)', 'SFD-O4', 'TBS_LUCID_H7', 'RP2350']:
    rows = [r for r in perlog if r['series'] == series]
    if not rows:
        continue
    print('\n== %s: %d logs, %d GPS velocity steps armed, %d EKF rows within 1 s of a 2 g pull' % (
        series, len(rows), sum(r['off']['n'] for r in rows), sum(r['off']['enh'] for r in rows)))
    print('   %-26s %8s %8s %8s %8s' % ('', 'off', 'bit 8', 'sAcc gated', 'sAcc always'))
    def line(name, f, fmt='%8s'):
        print('   %-26s' % name + ''.join(fmt % f(a) for a in ARMS))
    line('checks rejected', lambda a: '%d' % sum(r[a]['rej'] for r in rows))
    line('worst check ratio', lambda a: '%.2f' % max(r[a]['worst'] for r in rows))
    line('logs with a rejection', lambda a: '%d' % sum(1 for r in rows if r[a]['rej']))
    line('logged SV >= 1 (rows)', lambda a: '%d' % sum(r[a]['sv_over1'] for r in rows))
    line('logged SV max', lambda a: '%.2f' % max(r[a]['sv_max'] for r in rows))
    line('velocity rms, all (m/s)', lambda a: '%.3f' % math.sqrt(sum(r[a]['e2'] for r in rows) / max(1, sum(r[a]['en'] for r in rows))))
    line('velocity rms, pulls (m/s)', lambda a: '%.3f' % math.sqrt(sum(r[a]['e2h'] for r in rows) / max(1, sum(r[a]['enh'] for r in rows))))
    line('glitch flag share', lambda a: '%.3f' % np.nanmean([r[a]['glitch'] for r in rows]))
    for a in ('b8', 'sg', 'sa'):
        diff = collections.Counter()
        for r in rows:
            for k in set(r[a]['ekf']) | set(r['off']['ekf']):
                d = r[a]['ekf'][k] - r['off']['ekf'][k]
                if d:
                    diff[k[:60]] += d
        if diff:
            print('   EKF messages %s vs off: %s' % (a, dict(diff.most_common(5))))
import pickle
pickle.dump(perlog, open(os.path.join(D, PASS, 'perlog.pkl'), 'wb'))
