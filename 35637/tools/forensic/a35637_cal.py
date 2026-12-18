"""calibration of bit 8's lag model, and its vertical effect"""
import os
import math, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
for name in sys.argv[1:]:
    fl = flight(name, want=('GPS', 'EV', 'XKF1', 'XKF5'))
    arm = armed_windows(fl)
    runs = {tag: xhgf(name, tag) for tag in ('flown', 'flipped')}
    on_tag = 'flown' if any(r['OB'] for r in runs['flown']) else 'flipped'
    off_tag = 'flipped' if on_tag == 'flown' else 'flown'
    off = [r for r in runs[off_tag] if (r['VO'] & 1) and in_windows(r['t'], arm)]
    for core in sorted(set(r['C'] for r in off)):
        rr = [r for r in off if r['C'] == core and r['LE'] > 1.0]
        if len(rr) < 5:
            print('%s core %d: %d steps with the lag estimate over 1 m/s' % (name, core, len(rr)))
            continue
        inn = [math.hypot(r['IN'], r['IE']) for r in rr]
        le = [r['LE'] for r in rr]
        k = sum(i * l for i, l in zip(inn, le)) / sum(l * l for l in le)
        ratio = sorted(i / l for i, l in zip(inn, le))
        print('%s core %d: %d steps with the horizontal lag estimate over 1 m/s (p50 %.2f, p95 %.2f m/s); GPS disagreement p50 %.2f p95 %.2f m/s; disagreement / estimate: fit %.2f, p50 %.2f, p90 %.2f' % (
            name, core, len(rr), pct(le, 0.5), pct(le, 0.95), pct(inn, 0.5), pct(inn, 0.95), k, pct(ratio, 0.5), pct(ratio, 0.9)))
    # vertical: EKF VD against GPS VZ shifted by the best lag, on vs off
    gps = [g for g in fl['GPS'] if g.get('Status', 0) >= 3 and g.get('I', 0) == 0 and 'VZ' in g]
    gts, gvz = [g['TimeUS'] for g in gps], [g['VZ'] for g in gps]
    rb = {tag: replay_bin(name, tag, want=('XKF1', 'XKF5')) for tag in ('flown', 'flipped')}
    on_run = [r for r in runs[on_tag] if in_windows(r['t'], arm)]
    for core in sorted(set(r['C'] for r in on_run)):
        act_t = sorted(r['t'] for r in on_run if r['C'] == core and r['AD'] > 0)
        if not act_t:
            continue
        def near(t, w=1000000):
            i = bisect.bisect_left(act_t, t - w)
            return i < len(act_t) and act_t[i] <= t + w
        res = {}
        for tag in ('flown', 'flipped'):
            rows = [x for x in rb[tag]['XKF1'] if x.get('C') == core + 100 and 'VD' in x and in_windows(x['TimeUS'], arm)]
            best = None
            for lag_ms in range(0, 501, 20):
                e = [x['VD'] - v for x in rows for v in [interp(gts, gvz, x['TimeUS'] + lag_ms * 1000)] if v is not None]
                if e:
                    rms = math.sqrt(sum(a * a for a in e) / len(e))
                    if best is None or rms < best[1]:
                        best = (lag_ms, rms)
            res[tag] = (rows, best)
        lag = res[off_tag][1][0] * 1000
        out = []
        for tag in (off_tag, on_tag):
            rows = res[tag][0]
            e_all = [x['VD'] - v for x in rows for v in [interp(gts, gvz, x['TimeUS'] + lag)] if v is not None]
            e_act = [x['VD'] - v for x in rows if near(x['TimeUS']) for v in [interp(gts, gvz, x['TimeUS'] + lag)] if v is not None]
            out.append('%s rms %.3f (near acting %.3f, n=%d)' % ('on' if tag == on_tag else 'off',
                       math.sqrt(sum(a * a for a in e_all) / max(1, len(e_all))),
                       math.sqrt(sum(a * a for a in e_act) / max(1, len(e_act))), len(e_act)))
        print('   vertical core %d, %d steps acting: EKF VD against GPS VZ %d ms later: %s' % (core, len(act_t), lag / 1000, ' | '.join(out)))
