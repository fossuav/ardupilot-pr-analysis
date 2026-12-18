import os
import math, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    c = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    d = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return c / d if d else float('nan')
for name in sys.argv[1:]:
    fl = flight(name, want=('GPA', 'EV', 'PARM', 'XKF1', 'XKF5'))
    p = params(fl)
    delay = (p.get('EK3_GPS_DELAY') or p.get('GPS_DELAY_MS') or 220) * 1000
    arm = armed_windows(fl)
    gpa = sorted((x['TimeUS'], x['SAcc']) for x in fl['GPA'] if 'SAcc' in x and x.get('I', 0) == 0)
    gt = [t for t, _ in gpa]
    runs = {tag: xhgf(name, tag) for tag in ('flown', 'flipped')}
    off_tag = 'flipped' if any(r['OB'] for r in runs['flown']) else 'flown'
    rows = [r for r in runs[off_tag] if (r['VO'] & 1) and in_windows(r['t'], arm)]
    inn, sacc, est = [], [], []
    for r in rows:
        i = bisect.bisect_right(gt, r['t'] - delay) - 1
        if i < 0:
            continue
        inn.append(math.hypot(r['IN'], r['IE']))
        sacc.append(gpa[i][1])
        est.append(max(0.0, min(5.0, r['LE'] - 1.0)))
    hi = [k for k, v in enumerate(inn) if v > 2.0]
    print('%s (GPS delay %d ms): %d steps; correlation with |GPS disagreement|: speed accuracy %.2f, bit 8 estimate %.2f; speed accuracy p50 %.2f p95 %.2f max %.2f m/s; where disagreement > 2 m/s (n=%d) speed accuracy p50 %.2f, estimate p50 %.2f' % (
        name, delay / 1000, len(inn), corr(sacc, inn), corr(est, inn), pct(sacc, 0.5), pct(sacc, 0.95), max(sacc),
        len(hi), pct([sacc[k] for k in hi], 0.5), pct([est[k] for k in hi], 0.5)))
