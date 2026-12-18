"""One row per log: the GPS lag at high g, along and across the acceleration, upright and inverted,
with the signal and compass context. The reference is the IMU's own velocity (instrumented Replay)."""
import ast, concurrent.futures, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import lagfit as L
import replay_fleet as rf
D = os.environ.get('FORENSIC_DIR', '.')
G = 9.80665

def step_series(T, X, t):
    """value of a step series (T sorted) at times t"""
    i = np.clip(np.searchsorted(T, t, side='right') - 1, 0, len(T) - 1)
    return X[i]

def one(job):
    label, path = job
    kind, name = label.split(':')
    L.D = D + ('/acro/out' if kind == 'acro' else '/lag')
    rows = L.analyse([name])
    if not rows:
        return label, None
    r = rows[0]
    L.prepare_quiet = True
    L.prepare([r])
    # the residual with no extra lag, after drift and heading
    pred = L.rot(L.interp3(r['tg'], r['ti'], r['vi']), r['psi'])
    e = L.residual(r['tg'], r['vg'], pred, r['rate'])
    # horizontal acceleration over the 0.3 s before each sample, in the GPS (heading-corrected) frame
    dvh = L.rot(L.interp3(r['tg'], r['ti'], r['vi']) - L.interp3(r['tg'] - 0.3, r['ti'], r['vi']), r['psi'])[:, :2] / 0.3
    amag = np.hypot(dvh[:, 0], dvh[:, 1])
    ahat = dvh / np.maximum(amag, 1e-6)[:, None]
    along = e[:, 0] * ahat[:, 0] + e[:, 1] * ahat[:, 1]
    cross = ahat[:, 0] * e[:, 1] - ahat[:, 1] * e[:, 0]
    # flight log context: attitude (inverted), current, compass field, signal
    rf.WANT = ('XKQ', 'BAT', 'MAG', 'GPA', 'GPS', 'XKF1', 'XKF5', 'RFRH')
    fl = rf.parse_bin(path)
    # flight log time to the EKF's ms clock: the Replay frame header pairs them
    q = sorted((x['TimeUS'] * 1e-6, x['Q1'], x['Q2'], x['Q3'], x['Q4']) for x in fl['XKQ'] if x.get('C', 0) == 0 and 'Q4' in x)
    out = dict(label=label, n=len(r['tg']), psi=math.degrees(r['psi']))
    if q:
        qa = np.array(q)
        w, x, y, z = qa[:, 1], qa[:, 2], qa[:, 3], qa[:, 4]
        r33 = w * w - x * x - y * y + z * z  # body z axis's down component: negative when inverted
        inv = (r33 < 0).astype(float)
        tq = qa[:, 0]
        # XKF timestamps are flight TimeUS; XGPS times are EKF ms; align by the offset between them, taken from
        # the IMU velocity: both are in the same flight, and Replay's EKF ms clock is the flight's millis
        off = 0.0
        frac_inv = np.array([inv[(tq >= t - 1.0 + off) & (tq <= t + off)].mean() if np.any((tq >= t - 1.0 + off) & (tq <= t + off)) else 0.0 for t in r['tg']])
    else:
        frac_inv = np.zeros(len(r['tg']))
    bat = sorted((x['TimeUS'] * 1e-6, x['Curr']) for x in fl['BAT'] if x.get('Inst', x.get('I', 0)) == 0 and 'Curr' in x)
    mag = sorted((x['TimeUS'] * 1e-6, math.sqrt(x['MagX'] ** 2 + x['MagY'] ** 2 + x['MagZ'] ** 2)) for x in fl['MAG'] if x.get('I', 0) == 0 and 'MagZ' in x)
    if bat and mag:
        bt, bc = np.array(bat).T
        mt, mm = np.array(mag).T
        cur = np.interp(mt, bt, bc)
        sel = cur > 2
        if sel.sum() > 50 and np.ptp(cur[sel]) > 5:
            A = np.vstack([cur[sel], np.ones(sel.sum())]).T
            slope = np.linalg.lstsq(A, mm[sel], rcond=None)[0][0]
            out['mag_mG_per_A'] = float(slope)
            out['mag_spread'] = float(np.percentile(mm[sel], 95) - np.percentile(mm[sel], 5))
        out['curr_p95'] = float(np.percentile(bc, 95))
    gps = [x for x in fl['GPS'] if x.get('I', 0) == 0 and x.get('Status', 0) >= 3 and 'NSats' in x]
    gpa = [x for x in fl['GPA'] if x.get('I', 0) == 0 and 'SAcc' in x]
    if gps:
        out['sats_p50'] = float(np.median([x['NSats'] for x in gps]))
        out['hdop_p50'] = float(np.median([x['HDop'] for x in gps if 'HDop' in x]))
    if gpa:
        out['sacc_p50'] = float(np.median([x['SAcc'] for x in gpa]))
        out['sacc_p95'] = float(np.percentile([x['SAcc'] for x in gpa], 95))
    hi = r['peak'] >= 3.0
    out['n_hi'] = int(hi.sum())
    out['inv_hi'] = float(frac_inv[hi].mean()) if hi.any() else float('nan')
    # lag estimates at high g: the along-track error per unit of acceleration (s), and the fitted tau
    def lag_along(m):
        m = m & (amag > 5.0)
        if m.sum() < 8:
            return float('nan'), int(m.sum())
        return float(-np.median(along[m] / amag[m])), int(m.sum())
    out['lag_along_hi'], out['n_along_hi'] = lag_along(hi)
    out['lag_along_hi_up'], out['n_up'] = lag_along(hi & (frac_inv == 0))
    out['lag_along_hi_inv'], out['n_inv'] = lag_along(hi & (frac_inv > 0.2))
    m = hi & (amag > 5.0)
    out['cross_rms_hi'] = float(np.sqrt(np.mean(cross[m] ** 2))) if m.sum() >= 8 else float('nan')
    out['along_rms_hi'] = float(np.sqrt(np.mean(along[m] ** 2))) if m.sum() >= 8 else float('nan')
    if hi.sum() >= 15:
        st, _ = L.score([r], 'lpf', L.TAUS, lambda rr: rr['peak'] >= 3.0)
        out['tau_hi'] = float(L.TAUS[np.argmin(st)])
    # inverted samples at any g, to see inversion on its own
    out['lag_along_inv_any'], out['n_inv_any'] = lag_along((frac_inv > 0.2) & (r['peak'] >= 1.5))
    out['lag_along_up_any'], out['n_up_any'] = lag_along((frac_inv == 0) & (r['peak'] >= 1.5))
    return label, out

if __name__ == '__main__':
    # silence prepare()'s per-log heading line
    import builtins
    jobs = [l.split() for l in open(D + '/corr/logs.txt')]
    with concurrent.futures.ProcessPoolExecutor(8) as ex:
        for label, out in ex.map(one, jobs):
            print(repr((label, out)), flush=True)
