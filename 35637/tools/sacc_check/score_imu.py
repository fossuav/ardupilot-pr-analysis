"""Score each arm's EKF velocity against the IMU's own velocity, drift-corrected to GPS over +-4 s:
a truth that does not carry the receiver's lag over the few seconds of a pull."""
import collections, concurrent.futures, math, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'forensic'))
import lagfit as L
import common as C
D = os.environ.get('FORENSIC_DIR', '.')
# IMU_PASSES and IMU_ARMS pick other runs, e.g. 'sw' and 'off base t12' for the constant sweep
PASSES = os.environ.get('IMU_PASSES', 'ab ab25').split()
ARMS = tuple(os.environ.get('IMU_ARMS', 'off b8 sg sa').split())
uid = {l.split(' ', 1)[0]: l.split(' ', 1)[1].strip() for l in open(D + '/corr/uid.txt')}
SERIES = {'MambaH743v4 0035003E3230510B36353631': 'Mamba-0035 (analog)', 'MambaH743v4 001F00393230510736353631': 'Mamba-001F (digital)',
          'TBS_LUCID_H7 003E00263433510234303639': 'TBS_LUCID_H7', 'SmallFastDronev1 002200383233511636343932': 'SFD-O4',
          'RPI_UAVFC 99F517D8F49B1417BF1AA911': 'RP2350'}

def one(label):
    kind, name = label.split(':')
    L.D = D + ('/acro/out' if kind == 'acro' else '/lag')
    rows = L.analyse([name])
    if not rows:
        return label, None
    r = rows[0]
    L.prepare([r])
    vi = L.rot(r['vi'], r['psi'])
    # drift at GPS times, then the truth at any time
    pred = L.interp3(r['tg'], r['ti'], vi)
    res = r['vg'] - pred
    n = max(3, int(round(2 * L.W_S * r['rate'])) | 1)
    from scipy.ndimage import median_filter
    drift = np.stack([median_filter(res[:, j], size=n, mode='nearest') for j in range(3)], axis=1)
    def truth(t):
        v = L.interp3(t, r['ti'], vi)
        dr = np.stack([np.interp(t, r['tg'], drift[:, j]) for j in range(3)], axis=1)
        return v + dr
    out = {}
    for passname in PASSES:
        for a in ARMS:
            p = os.path.join(D, passname, 'out', '%s-%s.npz' % (label.replace(':', '_'), a))
            if not os.path.exists(p):
                continue
            x1 = np.load(p, allow_pickle=True)['x1']
            x1 = x1[x1[:, 1] == 100]  # core 0, the GPS lane on every airframe here
            if len(x1) < 10:
                continue
            t = x1[:, 0] * 1e-6
            ok = (t > r['ti'][0] + 5) & (t < r['ti'][-1] - 5)
            t, v = t[ok], x1[ok, 2:5]
            tr = truth(t)
            e = np.hypot(v[:, 0] - tr[:, 0], v[:, 1] - tr[:, 1])
            acc = np.hypot(*np.gradient(tr[:, :2], t, axis=0).T) / 9.80665
            # within 1 s after a 2 g moment, when a lagging GPS is furthest behind
            hi_t = t[acc > 2.0]
            if len(hi_t):
                idx = np.searchsorted(hi_t, t - 1.0)
                near = (idx < len(hi_t)) & (hi_t[np.minimum(idx, len(hi_t) - 1)] <= t)
            else:
                near = np.zeros(len(t), bool)
            out[(passname, a)] = (float(np.sum(e ** 2)), len(e), float(np.sum(e[near] ** 2)), int(near.sum()))
    return label, out

if __name__ == '__main__':
    labels = sorted({f.rsplit('-', 1)[0].replace('_', ':', 1) for f in os.listdir(os.path.join(D, PASSES[0], 'out')) if f.endswith('-off.npz')})
    agg = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0, 0.0, 0]))
    with concurrent.futures.ProcessPoolExecutor(8) as ex:
        for label, out in ex.map(one, labels):
            if not out:
                continue
            s = SERIES.get(uid.get(label, ''), '?')
            for k, (e2, n, e2h, nh) in out.items():
                a = agg[s][k]
                a[0] += e2; a[1] += n; a[2] += e2h; a[3] += nh
    titles = {'ab': 'EK3_GLITCH_RAD 0 (as flown)', 'ab25': 'EK3_GLITCH_RAD 25 (default)'}
    names = {'off': 'off', 'b8': 'bit 8', 'sg': 'sAcc gated', 'sa': 'sAcc always'}
    for passname in PASSES:
        gr = titles.get(passname, passname)
        print('\n%s: EKF velocity against the IMU truth, rms m/s, all / in the second after a 2 g moment' % gr)
        print('   %-18s' % '' + ''.join('%18s' % names.get(x, x) for x in ARMS))
        for s in ['Mamba-0035 (analog)', 'Mamba-001F (digital)', 'SFD-O4', 'TBS_LUCID_H7', 'RP2350']:
            cells = []
            for a in ARMS:
                e2, n, e2h, nh = agg[s][(passname, a)]
                cells.append('%18s' % ('%.3f / %.3f' % (math.sqrt(e2 / n) if n else float('nan'), math.sqrt(e2h / nh) if nh else float('nan'))))
            print('   %-18s' % s + ''.join(cells))
