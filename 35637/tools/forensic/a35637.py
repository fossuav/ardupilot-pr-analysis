"""#35637 forensic: what bit 8 did on each log, on the replay with it and without it."""
import os
import math, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

def gps_vel(fl):
    rows = [g for g in fl['GPS'] if g.get('Status', 0) >= 3 and g.get('I', 0) == 0 and 'GCrs' in g and 'VZ' in g]
    ts = [g['TimeUS'] for g in rows]
    vn = [g['Spd'] * math.cos(math.radians(g['GCrs'])) for g in rows]
    ve = [g['Spd'] * math.sin(math.radians(g['GCrs'])) for g in rows]
    return ts, vn, ve, rows

def ekf_vel(rb, core):
    rows = [x for x in rb['XKF1'] if x.get('C') == core + 100 and 'VE' in x]
    return [x['TimeUS'] for x in rows], rows

def agreement(ekf_ts, ekf_rows, gts, gvn, gve, lag_us, sel=None):
    """rms and p95 of |v_ekf(t) - v_gps(t + lag)| over the EKF rows sel picks."""
    errs = []
    for t, x in zip(ekf_ts, ekf_rows):
        if sel is not None and not sel(t):
            continue
        n, e = interp(gts, gvn, t + lag_us), interp(gts, gve, t + lag_us)
        if n is None or e is None:
            continue
        errs.append(math.hypot(x['VN'] - n, x['VE'] - e))
    if not errs:
        return float('nan'), float('nan'), 0
    return math.sqrt(sum(e * e for e in errs) / len(errs)), pct(errs, 0.95), len(errs)

for name in sys.argv[1:]:
    fl = flight(name, want=('GPS', 'IMU', 'EV', 'MODE', 'MSG', 'XKF1', 'XKF5'))
    arm = armed_windows(fl)
    imu = [(x['TimeUS'], math.sqrt(x['AccX'] ** 2 + x['AccY'] ** 2 + x['AccZ'] ** 2) / 9.80665)
           for x in fl['IMU'] if x.get('I', 0) == 0 and 'AccZ' in x and in_windows(x['TimeUS'], arm)]
    hi_g = [t for t, a in imu if a > 2.0]
    print('=' * 100)
    print('%s: armed %.0f s, specific force p99 %.2f g max %.2f g, %d IMU samples over 2 g' % (
        name, sum(min(b, imu[-1][0] if imu else a) - a for a, b in arm) * 1e-6 if imu else 0,
        pct([a for t, a in imu], 0.99) if imu else 0, max((a for t, a in imu), default=0), len(hi_g)))
    runs = {tag: xhgf(name, tag) for tag in ('flown', 'flipped')}
    on_tag = 'flown' if any(r['OB'] for r in runs['flown']) else 'flipped'
    off_tag = 'flipped' if on_tag == 'flown' else 'flown'
    on, off = runs[on_tag], runs[off_tag]
    print('  bit 8 was %s in the flight; "on" below is the %s replay' % ('ON' if on_tag == 'flown' else 'OFF', on_tag))
    gts, gvn, gve, grows = gps_vel(fl)
    rbs = {tag: replay_bin(name, tag) for tag in ('flown', 'flipped')}
    for core in sorted(set(r['C'] for r in on)):
        a = [r for r in on if r['C'] == core and in_windows(r['t'], arm)]
        b = {r['t']: r for r in off if r['C'] == core}
        if not a:
            continue
        gpsobs = [r for r in a if r['VO'] & 1]
        act = [r for r in a if r['ANE'] > 0]
        sd = [math.sqrt(r['ANE']) for r in act]
        actd = [r for r in a if r['AD'] > 0]
        would = [r for r in a if r['LE'] - 1.0 > 0]
        blocked = collections.Counter()
        for r in would:
            if not (r['VO'] & 1):
                blocked['not GPS velocity'] += 1
            elif r['BI']:
                blocked['bad IMU data'] += 1
            elif r['SK']:
                blocked['bad IMU data this step'] += 1
            elif r['CH']:
                blocked['clip hold'] += 1
            elif r['ANE'] == 0:
                blocked['other (vertical axis rule)'] += 1
        dur = (a[-1]['t'] - a[0]['t']) * 1e-6
        print('  core %d: %d GPS velocity steps armed (%.0f s), %d with the GPS velocity observed' % (core, len(a), dur, len(gpsobs)))
        print('    acted (horizontal): %d steps (%.1f%%), extra sd p50 %.2f p95 %.2f max %.2f m/s; vertical %d steps' % (
            len(act), 100.0 * len(act) / len(a), pct(sd, 0.5), pct(sd, 0.95), max(sd, default=0), len(actd)))
        print('    would have acted on %d steps (lag estimate over 1 m/s); stood down on %d: %s' % (
            len(would), sum(blocked.values()), dict(blocked)))
        # test ratios, paired
        pairs = [(r, b[r['t']]) for r in a if r['t'] in b]
        von = [p[0]['VTR'] for p in pairs]
        voff = [p[1]['VTR'] for p in pairs]
        print('    velocity test ratio  off: p50 %.3f p99 %.3f max %.2f, %d steps >= 1 | on: p50 %.3f p99 %.3f max %.2f, %d steps >= 1' % (
            pct(voff, 0.5), pct(voff, 0.99), max(voff, default=0), sum(1 for v in voff if v >= 1),
            pct(von, 0.5), pct(von, 0.99), max(von, default=0), sum(1 for v in von if v >= 1)))
        ap = [p for p in pairs if p[0]['ANE'] > 0]
        if ap:
            print('    where it acted: test ratio off p50 %.3f max %.2f -> on p50 %.3f max %.2f' % (
                pct([p[1]['VTR'] for p in ap], 0.5), max(p[1]['VTR'] for p in ap),
                pct([p[0]['VTR'] for p in ap], 0.5), max(p[0]['VTR'] for p in ap)))
        # does the lag estimate point at the steps where GPS disagrees? (off run's innovations)
        offa = [b[r['t']] for r in a if r['t'] in b and (b[r['t']]['VO'] & 1)]
        inn = [math.hypot(r['IN'], r['IE']) for r in offa]
        ws = [max(0.0, min(5.0, r['LE'] - 1.0)) for r in offa]
        if offa:
            hi = [i for i, w in zip(inn, ws) if w > 0]
            lo = [i for i, w in zip(inn, ws) if w == 0]
            mi, mw = sum(inn) / len(inn), sum(ws) / len(ws)
            cov = sum((i - mi) * (w - mw) for i, w in zip(inn, ws))
            den = math.sqrt(sum((i - mi) ** 2 for i in inn) * sum((w - mw) ** 2 for w in ws)) or float('nan')
            print('    off run |NE innovation|: p50 %.2f p95 %.2f where the estimate is over 1 m/s (n=%d), p50 %.2f p95 %.2f elsewhere (n=%d); correlation with the would-be sd %.2f' % (
                pct(hi, 0.5), pct(hi, 0.95), len(hi), pct(lo, 0.5), pct(lo, 0.95), len(lo), cov / den if den == den else float('nan')))
            big = [(i, w) for i, w in zip(inn, ws) if i > 2.0]
            if big:
                print('    off run steps with |NE innovation| > 2 m/s: %d, of which the estimate was over 1 m/s on %d' % (
                    len(big), sum(1 for i, w in big if w > 0)))
        # velocity agreement with GPS advanced by its lag
        ts_on, rows_on = ekf_vel(rbs[on_tag], core)
        ts_off, rows_off = ekf_vel(rbs[off_tag], core)
        best = None
        for lag_ms in range(0, 501, 20):
            rms, _, n = agreement(ts_off, rows_off, gts, gvn, gve, lag_ms * 1000, sel=lambda t: in_windows(t, arm))
            if n and (best is None or rms < best[1]):
                best = (lag_ms, rms)
        lag = best[0] * 1000
        act_t = sorted(r['t'] for r in act)
        def near_act(t, w=1000000):
            i = bisect.bisect_left(act_t, t - w)
            return i < len(act_t) and act_t[i] <= t + w
        for label, sel in (('armed', lambda t: in_windows(t, arm)), ('within 1 s of it acting', near_act)):
            r_off = agreement(ts_off, rows_off, gts, gvn, gve, lag, sel)
            r_on = agreement(ts_on, rows_on, gts, gvn, gve, lag, sel)
            print('    EKF velocity against GPS %d ms later, %s: off rms %.3f p95 %.3f | on rms %.3f p95 %.3f m/s (n=%d)' % (
                best[0], label, r_off[0], r_off[1], r_on[0], r_on[1], r_on[2]))
        # how far bit 8 moved the EKF's velocity
        don = {x['TimeUS']: x for x in rows_on}
        dv = [math.sqrt(sum((x[k] - don[x['TimeUS']][k]) ** 2 for k in ('VN', 'VE', 'VD')))
              for x in rows_off if x['TimeUS'] in don and in_windows(x['TimeUS'], arm)]
        print('    velocity moved by bit 8: p95 %.3f max %.2f m/s' % (pct(dv, 0.95), max(dv, default=0)))
    # status and messages
    for tag in ('flown', 'flipped'):
        rows4 = [x for x in rbs[tag]['XKF4'] if x.get('C', 0) >= 100 and 'SS' in x and in_windows(x['TimeUS'], arm)]
        for c in sorted(set(x['C'] for x in rows4)):
            rr = [x for x in rows4 if x['C'] == c]
            gl = sum(1 for x in rr if int(x['SS']) & (1 << 14))
            print('  %-7s core %d: GPS glitching flag on %.1f%% of armed XKF4 rows' % (tag, c - 100, 100.0 * gl / max(1, len(rr))))
    msgs = {}
    for tag in ('flown', 'flipped'):
        msgs[tag] = collections.Counter(l.strip() for l in open('%s/out/%s-%s.txt' % (D, name, tag), errors='replace')
                                        if 'EKF3' in l and not l.startswith(('XHGF', 'XYCS')))
    diff = {m: (msgs['flown'][m], msgs['flipped'][m]) for m in set(msgs['flown']) | set(msgs['flipped']) if msgs['flown'][m] != msgs['flipped'][m]}
    print('  EKF3 messages that differ (flown, flipped):', diff if diff else 'none')
