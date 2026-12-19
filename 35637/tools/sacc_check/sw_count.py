"""Logged XKF4 rows with SV >= 1 (re-run cores) and the logs whose EKF messages differ, per quad.

usage: sw_count.py FORENSIC_DIR PASS "ARM ARM..." (the first arm is the reference)"""
import collections, os, sys
import numpy as np
D = sys.argv[1]
P = sys.argv[2]
arms = sys.argv[3].split()
uid = {l.split(' ', 1)[0]: l.split(' ', 1)[1].strip() for l in open(D + '/corr/uid.txt')}
SERIES = {'MambaH743v4 0035003E3230510B36353631': 'Mamba-0035', 'MambaH743v4 001F00393230510736353631': 'Mamba-001F',
          'TBS_LUCID_H7 003E00263433510234303639': 'TBS_LUCID_H7', 'SmallFastDronev1 002200383233511636343932': 'SmallFastDronev1',
          'RPI_UAVFC 99F517D8F49B1417BF1AA911': 'RPI_UAVFC'}
agg = collections.defaultdict(lambda: collections.defaultdict(int))
ekfd = collections.defaultdict(list)
for f in sorted(os.listdir(os.path.join(D, P, 'out'))):
    if not f.endswith('-off.npz'):
        continue
    stem = f[:-len('-off.npz')]
    label = stem.replace('_', ':', 1)
    s = SERIES.get(uid.get(label, ''), '?')
    z = {a: np.load(os.path.join(D, P, 'out', '%s-%s.npz' % (stem, a)), allow_pickle=True) for a in arms}
    for a in arms:
        x4 = z[a]['x4']
        agg[s][a] += int((x4[:, 2] >= 1).sum()) if len(x4) else 0
        agg[s][a + ':max'] = max(agg[s][a + ':max'], float(x4[:, 2].max()) if len(x4) else 0)
    base = list(z[arms[0]]['ekf'])
    for a in arms[1:]:
        if list(z[a]['ekf']) != base:
            ekfd[a].append((label, len(base), len(z[a]['ekf'])))
    agg[s]['logs'] += 1
for s in sorted(agg):
    print('%-18s logs %2d  ' % (s, agg[s]['logs']) + '  '.join('%s %d (max %.2f)' % (a, agg[s][a], agg[s][a + ':max']) for a in arms))
for a in arms[1:]:
    print('EKF messages differ from %s for %s on %d logs:' % (arms[0], a, len(ekfd[a])))
    for x in ekfd[a]:
        print('   ', x)
