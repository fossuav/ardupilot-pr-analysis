"""Pool the M10 logs by airframe series: lag by peak acceleration, and models cross-validated."""
import os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lagfit as L
import lagmodel as M
ACRO = os.environ.get('FORENSIC_ACRO_DIR', '.')

def acro_series():
    boots = {}
    for line in open(os.path.join(ACRO, 'fingerprint.txt')):
        f = line.split()
        m = re.search(r' boot (\d+)', line)
        if m and ' replay 1 ' in line:
            boots[f[0].replace('.bin', '')] = int(m.group(1))
    have = {n.replace('.txt', '') for n in os.listdir(os.path.join(ACRO, 'out')) if n.endswith('.txt')}
    a = sorted(n for n, b in boots.items() if n in have and b < 600)
    b = sorted(n for n, b in boots.items() if n in have and b >= 600)
    return a, b

def load_series(dirname, names):
    L.D = dirname
    rows = L.analyse(names)
    L.prepare(rows)
    M.prep(rows)
    return rows

if __name__ == '__main__':
    a, b = acro_series()
    lagdir = os.environ.get('FORENSIC_LAG_DIR', '.')
    series = {
        'AutoAcro A': (ACRO + '/out', a),
        'AutoAcro B': (ACRO + '/out', b),
        'RP2350': (lagdir, ['rp29', 'rp30', 'rp31', 'rp32', 'rp34', 'rp35']),
        'throw quad': (lagdir, ['m13', 'm14', 'm15', 'm16', 'm22', 'm25', 'm26', 'm27']),
        'SFD-O4': (lagdir, ['o113', 'o114', 'o115']),
    }
    rows = {}
    for label, (d, names) in series.items():
        rows[label] = load_series(d, names)
        print('%s: %d logs, %d GPS samples' % (label, len(rows[label]), sum(len(r['tg']) for r in rows[label])), flush=True)
    # the lag by peak acceleration, per series
    bins = [0, 0.5, 1, 2, 3, 4, 5, 6, 8, 99]
    print('\nextra lag (first-order tau, s) by the peak acceleration in the second before, n in brackets')
    print('%-11s' % 'peak g' + ''.join('%16s' % l for l in rows))
    for lo, hi in zip(bins, bins[1:]):
        cells = []
        for label, rr in rows.items():
            L.D = series[label][0]
            sel = lambda r, lo=lo, hi=hi: (r['peak'] >= lo) & (r['peak'] < hi)
            cnt = sum(int(sel(r).sum()) for r in rr)
            if cnt < 15:
                cells.append('%16s' % '-')
                continue
            st, _ = L.score(rr, 'lpf', L.TAUS, sel)
            s0, _ = L.score(rr, 'delay', [0.0], sel)
            cells.append('%16s' % ('%.2f (%d) %.1f>%.1f' % (L.TAUS[np.argmin(st)], cnt, s0[0], st.min())))
        print('%-11s' % ('%g-%s' % (lo, ('%g' % hi) if hi < 99 else 'up')) + ''.join(cells))
    if os.environ.get('LAG_BINS_ONLY'):
        sys.exit(0)
    # models: fitted on each series, tested on every series
    print('\nmodel tau = k * max(0, peak - a0) capped %.1f s: rms all / at >= 2 g peak' % M.CAP)
    fits = {}
    for label, rr in rows.items():
        fits[label] = M.fit(rr)
    head = '%-26s' % 'fitted on \\ tested on'
    print(head + ''.join('%18s' % l for l in rows))
    base = []
    for name, k, a0, tc in [('no extra lag', 0, 0, 0.0)] + [('const %.2f' % c, 0, 0, c) for c in (0.08, 0.12, 0.16)]:
        print('%-26s' % name + ''.join('%18s' % ('%.3f / %.2f' % M.evaluate(rr, k, a0, tau_const=tc)[:2]) for rr in rows.values()))
    for label, (s, k, a0) in fits.items():
        print('%-26s' % ('%s: %.2f x (pk-%.1f)' % (label, k, a0)) + ''.join('%18s' % ('%.3f / %.2f' % M.evaluate(rr, k, a0)[:2]) for rr in rows.values()))
    # one pooled fit over every series but SFD-O4
    pooled = [r for lab, rr in rows.items() if lab != 'SFD-O4' for r in rr]
    s, k, a0 = M.fit(pooled)
    print('%-26s' % ('pooled (no O4): %.2f x (pk-%.1f)' % (k, a0)) + ''.join('%18s' % ('%.3f / %.2f' % M.evaluate(rr, k, a0)[:2]) for rr in rows.values()))
