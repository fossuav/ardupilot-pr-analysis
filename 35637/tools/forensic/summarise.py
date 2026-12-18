import os
import ast, collections, math
import numpy as np
D = os.environ.get('FORENSIC_CORR_DIR', '.') + '/'
uid = {l.split(' ', 1)[0]: l.split(' ', 1)[1].strip() for l in open(D + 'uid.txt')}
meta = {}
for line in open(D + 'meta.txt'):
    label, rest = line.split(' ', 1)
    meta[label] = ast.literal_eval(rest)
rows = []
for line in (l for l in open(D + 'perlog.txt') if l.startswith('(')):
    label, out = eval(line, {'__builtins__': {}, 'nan': float('nan'), 'None': None})
    if out is None:
        continue
    out['fc'] = {'MambaH743v4 0035003E3230510B36353631': 'Mamba-0035 (analog)', 'MambaH743v4 001F00393230510736353631': 'Mamba-001F (digital)',
                 'RPI_UAVFC 99F517D8F49B1417BF1AA911': 'RP2350', 'SmallFastDronev1 002200383233511636343932': 'SFD-O4',
                 'TBS_LUCID_H7 003E00263433510234303639': 'TBS_LUCID_H7'}.get(uid.get(label, ''), uid.get(label, '?'))
    out['date'] = meta.get(label, {}).get('date', '?')
    out['osd'] = meta.get(label, {}).get('OSD_TYPE')
    rows.append(out)
def med(v):
    v = [x for x in v if x == x]
    return np.median(v) if v else float('nan')
def wmed(rows, key, nkey):
    # pooled: weight each log by its sample count
    vals = []
    for r in rows:
        if r.get(key) == r.get(key) and r.get(key) is not None and r.get(nkey, 0) >= 8:
            vals += [r[key]] * r[nkey]
    return (np.median(vals), len(vals)) if vals else (float('nan'), 0)
print('%-22s %5s %7s | %-22s %-22s %-22s | %6s %6s | %5s %5s %5s %5s | %7s %6s' % (
    'flight controller', 'logs', 'n>=3g', 'lag along >=3g (n)', 'upright (n)', 'inverted (n)', 'along', 'cross', 'sats', 'hdop', 'sAcc', 'sAc95', 'mG/A', 'inv@3g'))
for fc in ['Mamba-0035 (analog)', 'Mamba-001F (digital)', 'SFD-O4', 'TBS_LUCID_H7', 'RP2350']:
    rr = [r for r in rows if r['fc'] == fc]
    la, n = wmed(rr, 'lag_along_hi', 'n_along_hi')
    lu, nu = wmed(rr, 'lag_along_hi_up', 'n_up')
    li, ni = wmed(rr, 'lag_along_hi_inv', 'n_inv')
    print('%-22s %5d %7d | %6.3f s (%5d)        %6.3f s (%5d)        %6.3f s (%5d)        | %6.2f %6.2f | %5.0f %5.2f %5.2f %5.2f | %7.2f %6.2f' % (
        fc, len(rr), sum(r['n_hi'] for r in rr), la, n, lu, nu, li, ni,
        med([r.get('along_rms_hi', float('nan')) for r in rr]), med([r.get('cross_rms_hi', float('nan')) for r in rr]),
        med([r.get('sats_p50', float('nan')) for r in rr]), med([r.get('hdop_p50', float('nan')) for r in rr]),
        med([r.get('sacc_p50', float('nan')) for r in rr]), med([r.get('sacc_p95', float('nan')) for r in rr]),
        med([r.get('mag_mG_per_A', float('nan')) for r in rr]), med([r.get('inv_hi', float('nan')) for r in rr])))
# inversion at any g (>= 1.5 g peak)
print('\nlag along the acceleration at a 1.5 g or higher peak, upright vs inverted for 20% or more of the second before')
for fc in ['Mamba-0035 (analog)', 'Mamba-001F (digital)', 'SFD-O4', 'TBS_LUCID_H7', 'RP2350']:
    rr = [r for r in rows if r['fc'] == fc]
    lu, nu = wmed(rr, 'lag_along_up_any', 'n_up_any')
    li, ni = wmed(rr, 'lag_along_inv_any', 'n_inv_any')
    print('  %-22s upright %6.3f s (n=%5d)   inverted %6.3f s (n=%5d)' % (fc, lu, nu, li, ni))
# correlation across logs with enough high-g samples
sel = [r for r in rows if r.get('n_along_hi', 0) >= 20 and r.get('lag_along_hi') == r.get('lag_along_hi')]
def spearman(a, b):
    a, b = np.array(a), np.array(b)
    ok = ~(np.isnan(a) | np.isnan(b))
    a, b = a[ok], b[ok]
    if len(a) < 6:
        return float('nan'), len(a)
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1]), len(a)
print('\nacross %d logs with 20+ high-g samples: Spearman correlation of the lag along the acceleration with' % len(sel))
lag = [r['lag_along_hi'] for r in sel]
for key, what in (('inv_hi', 'share inverted at high g'), ('sats_p50', 'satellites'), ('hdop_p50', 'HDOP'), ('sacc_p50', 'speed accuracy p50'),
                  ('sacc_p95', 'speed accuracy p95'), ('mag_mG_per_A', 'compass field change per amp'), ('mag_spread', 'compass field spread'),
                  ('curr_p95', 'current p95'), ('cross_rms_hi', 'cross-track error at high g'), ('psi', 'heading correction')):
    rho, n = spearman(lag, [r.get(key, float('nan')) for r in sel])
    print('  %-32s rho %+.2f (n=%d)' % (what, rho, n))
# within the lagging flight controllers only
for fc in ['TBS_LUCID_H7', 'RP2350', 'Mamba-0035 (analog)']:
    rr = [r for r in sel if r['fc'] == fc]
    print('\n%s: per log lag along / inverted share / sats / sAcc95 / mG per A / cross rms' % fc)
    for r in sorted(rr, key=lambda r: r['date']):
        print('   %-48s %s  lag %6.3f  inv %.2f  sats %4.0f  sAcc95 %.2f  mG/A %6.2f  cross %.2f  n %d' % (
            r['label'][:48], r['date'], r['lag_along_hi'], r.get('inv_hi', float('nan')), r.get('sats_p50', float('nan')),
            r.get('sacc_p95', float('nan')), r.get('mag_mG_per_A', float('nan')), r.get('cross_rms_hi', float('nan')), r['n_along_hi']))
