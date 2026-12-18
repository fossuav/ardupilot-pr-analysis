"""Cross-validate a lag that follows the dynamics: a first-order filter whose time constant is
k * max(0, peak - a0), capped, with peak the largest acceleration in the second before."""
import math, os, sys
import numpy as np
from scipy.ndimage import median_filter, maximum_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagfit as L
G = 9.80665
CAP = 0.4
DEC_HZ = 25.0

def prep(rows):
    for r in rows:
        # decimate the IMU velocity to 50 Hz for the time-varying filter
        t = np.arange(r['ti'][0], r['ti'][-1], 1.0 / DEC_HZ)
        v = L.interp3(t, r['ti'], r['vi'])
        a = np.linalg.norm(np.gradient(v, t, axis=0), axis=1) / G
        a = median_filter(a, size=3, mode='nearest')
        # peak over the preceding second
        n = int(DEC_HZ)
        peak = maximum_filter1d(a, size=n, origin=(n - 1) // 2, mode='nearest')
        r['t50'], r['v50'], r['p50'] = t, v, peak

def tv_lpf(t, v, tau):
    dt = 1.0 / DEC_HZ
    alpha = (1.0 - np.exp(-dt / np.maximum(tau, 1e-3))).tolist()
    out = np.empty_like(v)
    for j in range(3):
        x = v[:, j].tolist()
        y = [x[0]] * len(x)
        prev = x[0]
        for i in range(1, len(x)):
            prev = prev + alpha[i] * (x[i] - prev)
            y[i] = prev
        out[:, j] = y
    return out

def resid(r, pred, sel):
    p = L.rot(L.interp3(r['tg'], r['t50'], pred), r['psi'])
    e = L.residual(r['tg'], r['vg'], p, r['rate'])
    return e[sel, 0] ** 2 + e[sel, 1] ** 2

def evaluate(rows, k, a0, tau_const=None, hi_g=2.0):
    all_e, hi_e = [], []
    for r in rows:
        if tau_const is None:
            tau = np.minimum(CAP, k * np.maximum(0.0, r['p50'] - a0))
        else:
            tau = np.full(len(r['t50']), tau_const)
        pred = tv_lpf(r['t50'], r['v50'], tau) if (tau_const is None or tau_const > 0) else r['v50']
        all_e.append(resid(r, pred, np.ones(len(r['tg']), bool)))
        hi_e.append(resid(r, pred, r['peak'] >= hi_g))
    a, h = np.concatenate(all_e), np.concatenate(hi_e)
    return math.sqrt(a.mean()), math.sqrt(h.mean()) if len(h) else float('nan'), len(h)

def fit(rows):
    best = None
    for a0 in (0.0, 0.5, 1.0, 2.0):
        for k in (0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10):
            s_all, s_hi, _ = evaluate(rows, k, a0)
            if best is None or s_all < best[0]:
                best = (s_all, k, a0)
    return best

if __name__ == '__main__':
    sets = {'RP2350': ['rp29', 'rp30', 'rp31', 'rp32', 'rp34', 'rp35'],
            'Marmotte': ['m13', 'm14', 'm15', 'm16', 'm22', 'm25', 'm26', 'm27']}
    rows = {}
    for label, names in sets.items():
        rows[label] = L.analyse(names)
        L.prepare(rows[label])
        prep(rows[label])
    for train, test in (('RP2350', 'Marmotte'), ('Marmotte', 'RP2350')):
        s, k, a0 = fit(rows[train])
        print('fitted on %s: tau = %.2f s/g x max(0, peak - %.1f g), capped %.1f s' % (train, k, a0, CAP))
        for label in (train, test):
            none = evaluate(rows[label], 0, 0, tau_const=0.0)
            const = min((evaluate(rows[label], 0, 0, tau_const=c) + (c,) for c in (0.04, 0.08, 0.12, 0.16, 0.2)), key=lambda x: x[0])
            model = evaluate(rows[label], k, a0)
            print('  on %-8s: rms all / at >= 2 g peak (n=%d): no extra lag %.3f / %.2f | best constant tau %.2f s %.3f / %.2f | this model %.3f / %.2f' % (
                label, model[2], none[0], none[1], const[3], const[0], const[1], model[0], model[1]))
