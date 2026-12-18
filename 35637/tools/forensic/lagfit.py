"""Fit the M10's velocity lag against IMU-only velocity, overall and by acceleration.

For each GPS sample (at the EKF's delay-compensated time) the residual GPS - model(IMU velocity) is
the receiver's error under that model plus the IMU velocity's slow drift; the drift is a running
median over +-W s, and the score is the rms of what remains, horizontally."""
import glob, math, os, sys
import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import lfilter
D = os.environ.get('FORENSIC_LAG_DIR', '.')
G = 9.80665
W_S = 4.0
DELAYS = np.arange(0.0, 0.62, 0.02)
TAUS = np.arange(0.02, 1.22, 0.02)
BINS_G = [0, 0.5, 1, 2, 3, 4, 6, 99]

def load(name, core=0):
    ti, vi, tg, vg, sa = [], [], [], [], []
    for line in open(os.path.join(D, name + '.txt')):
        f = line.split(',')
        if len(f) < 6 or int(f[2]) != core:
            continue
        if f[0] == 'XIMU':
            ti.append(int(f[1])); vi.append((float(f[3]), float(f[4]), float(f[5])))
        else:
            tg.append(int(f[1])); vg.append((float(f[3]), float(f[4]), float(f[5]))); sa.append(float(f[6]))
    if len(ti) < 2 or len(tg) < 2:
        return np.array([]), np.zeros((0, 3)), np.array([]), np.zeros((0, 3)), np.array([])
    ti, vi = np.array(ti) * 1e-3, np.array(vi)
    # one sample per IMU time
    ti, idx = np.unique(ti, return_index=True)
    vi = vi[idx]
    tg, vg, sa = np.array(tg) * 1e-3, np.array(vg), np.array(sa)
    tg, idx = np.unique(tg, return_index=True)
    return ti, vi, tg, vg[idx], sa[idx]

def interp3(t, T, V):
    return np.stack([np.interp(t, T, V[:, j]) for j in range(3)], axis=1)

def lpf(T, V, tau):
    dt = np.diff(T, prepend=T[0])
    dt[0] = dt[1] if len(dt) > 1 else 0.0
    a = 1.0 - np.exp(-np.clip(dt, 0, 0.1) / tau)
    out = np.empty_like(V)
    out[0] = V[0]
    for i in range(1, len(V)):  # variable dt: explicit loop, vectorised over the axes
        out[i] = out[i - 1] + a[i] * (V[i] - out[i - 1])
    return out

def lpf_fast(T, V, tau):
    # IMU steps are near-uniform: use the median dt for a fixed-coefficient filter
    dt = np.median(np.diff(T))
    a = 1.0 - math.exp(-dt / tau)
    return np.stack([lfilter([a], [1, -(1 - a)], V[:, j], zi=[V[0, j] * (1 - a)])[0] for j in range(3)], axis=1)

def residual(tg, vg, pred, rate_hz):
    r = vg - pred
    n = max(3, int(round(2 * W_S * rate_hz)) | 1)
    drift = np.stack([median_filter(r[:, j], size=n, mode='nearest') for j in range(3)], axis=1)
    return r - drift

def analyse(names):
    rows = []
    for name in names:
        ti, vi, tg, vg, sa = load(name)
        if len(tg) < 50 or len(ti) < 500:
            continue
        # keep GPS samples inside the IMU span and moving (the receiver reports a velocity below 0.5 m/s noisily)
        keep = (tg > ti[0] + 1) & (tg < ti[-1] - 1)
        tg, vg, sa = tg[keep], vg[keep], sa[keep]
        rate = 1.0 / np.median(np.diff(tg))
        acc = np.linalg.norm(interp3(tg + 0.05, ti, vi) - interp3(tg - 0.05, ti, vi), axis=1) / 0.1 / G
        # the largest acceleration in the second before each sample, from the IMU at its own rate
        ai = np.linalg.norm(np.gradient(vi, ti, axis=0)[:, :2] if os.environ.get('LAG_HORIZ') else np.gradient(vi, ti, axis=0), axis=1) / G
        ai = median_filter(ai, size=5, mode='nearest')
        def peak_at(t):
            i0, i1 = np.searchsorted(ti, t - 1.0), np.searchsorted(ti, t)
            return ai[i0:i1].max() if i1 > i0 else ai[min(i0, len(ai) - 1)]
        peak = np.array([peak_at(t) for t in tg])
        spd = np.linalg.norm(vg[:, :2], axis=1)
        dv = np.linalg.norm((interp3(tg, ti, vi) - interp3(tg - 0.5, ti, vi))[:, :2], axis=1)
        rows.append(dict(name=name, ti=ti, vi=vi, tg=tg, vg=vg, sa=sa, rate=rate, acc=acc, peak=peak, spd=spd, psi=0.0, dv=dv))
    return rows

def rot(pred, psi):
    c, s_ = math.cos(psi), math.sin(psi)
    out = pred.copy()
    out[:, 0] = c * pred[:, 0] - s_ * pred[:, 1]
    out[:, 1] = s_ * pred[:, 0] + c * pred[:, 1]
    return out

def score(rows, model, params, sel=None):
    """rms horizontal residual per parameter, pooled over rows, optionally on selected samples"""
    out = []
    for p in params:
        num, n = 0.0, 0
        pooled = []
        for r in rows:
            if model == 'delay':
                pred = rot(interp3(r['tg'] - p, r['ti'], r['vi']), r['psi'])
            else:
                pred = rot(interp3(r['tg'], r['ti'], r['lpf'][p]), r['psi'])
            e = residual(r['tg'], r['vg'], pred, r['rate'])
            m = np.ones(len(e), bool) if sel is None else sel(r)
            if os.environ.get('LAG_ROBUST'):
                pooled.append(np.hypot(e[m, 0], e[m, 1]))
            num += float(np.sum(e[m, 0] ** 2 + e[m, 1] ** 2))
            n += int(m.sum())
        if os.environ.get('LAG_ROBUST'):
            v = np.concatenate(pooled) if pooled else np.array([])
            out.append(float(np.median(v)) if len(v) else float('nan'))
        else:
            out.append(math.sqrt(num / n) if n else float('nan'))
    return np.array(out), n

def prepare(rows):
    for r in rows:
        r['lpf'] = {tau: lpf_fast(r['ti'], r['vi'], tau) for tau in TAUS}
        # a constant heading correction for the IMU velocity, fitted with the lag
        best = None
        for psi_deg in np.arange(-20, 20.5, 1.0):
            r['psi'] = math.radians(psi_deg)
            st, _ = score([r], 'lpf', TAUS[::3])
            if best is None or st.min() < best[0]:
                best = (st.min(), psi_deg)
        r['psi'] = math.radians(best[1])
        print('   %s: heading correction %+.0f deg' % (r['name'], best[1]))

def report(label, rows):
    prepare(rows)
    sd, n = score(rows, 'delay', DELAYS)
    st, _ = score(rows, 'lpf', TAUS)
    s0, _ = score(rows, 'delay', [0.0])
    print('%s: %d GPS samples; no extra lag rms %.3f; best extra delay %.2f s (rms %.3f); best first-order tau %.2f s (rms %.3f)' % (
        label, n, s0[0], DELAYS[np.argmin(sd)], sd.min(), TAUS[np.argmin(st)], st.min()))
    for key, what, bins in (('dv', 'horizontal velocity change over the 0.5 s before (m/s)', [0, 1, 2, 4, 6, 10, 15, 99]),):
        print('  by %s:' % what)
        for lo, hi in zip(bins, bins[1:]):
            sel = lambda r, lo=lo, hi=hi: (r[key] >= lo) & (r[key] < hi)
            cnt = sum(int(sel(r).sum()) for r in rows)
            if cnt < 15:
                continue
            sd, _ = score(rows, 'delay', DELAYS, sel)
            st, _ = score(rows, 'lpf', TAUS, sel)
            s0, _ = score(rows, 'delay', [0.0], sel)
            print('   %4.1f-%-4s: n %5d  rms with no extra lag %.2f | delay %.2f s -> %.2f | tau %.2f s -> %.2f' % (
                lo, ('%.0f' % hi) if hi < 99 else 'up', cnt, s0[0], DELAYS[np.argmin(sd)], sd.min(), TAUS[np.argmin(st)], st.min()))

if __name__ == '__main__':
    groups = {}
    for arg in sys.argv[1:]:
        label, names = arg.split('=')
        groups[label] = names.split('+')
    for label, names in groups.items():
        report(label, analyse(names))
