import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagfit as L
import pool as P
a, b = P.acro_series()
L.D = P.ACRO + '/out'
rows = L.analyse(a)
L.prepare(rows)
out = []
for r in rows:
    sel = r['peak'] >= 6
    if sel.sum() < 5:
        continue
    pred = L.rot(L.interp3(r['tg'], r['ti'], r['vi']), r['psi'])
    e = L.residual(r['tg'], r['vg'], pred, r['rate'])
    eh = np.hypot(e[:, 0], e[:, 1])
    out.append((float(np.sqrt(np.mean(eh[sel] ** 2))), int(sel.sum()), float(np.percentile(eh[sel], 50)), float(eh[sel].max()), r['name'], float(r['peak'].max()), float(np.degrees(r['psi']))))
out.sort(reverse=True)
print('rms / n / p50 / max (m/s) of the horizontal residual at a 6 g or higher peak, by log')
for o in out[:14]:
    print('  %6.2f  n=%4d  p50 %.2f  max %6.2f  %s (peak %.1f g, heading corr %+.0f)' % o[:4] + () if False else '  %6.2f  n=%4d  p50 %.2f  max %6.2f  %-45s peak %.1f g, heading %+.0f deg' % (o[0], o[1], o[2], o[3], o[4], o[5], o[6]))
tot = sum(o[1] for o in out)
print('logs with 6 g peaks: %d, samples %d; the worst 3 logs hold %d of them' % (len(out), tot, sum(o[1] for o in out[:3])))
