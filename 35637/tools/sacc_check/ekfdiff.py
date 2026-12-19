"""Which EKF messages each arm adds or drops against the first, per log and in total.

usage: ekfdiff.py FORENSIC_DIR PASS "off ARM..." """
import collections, os, sys
import numpy as np
D, P = sys.argv[1], sys.argv[2]
arms = sys.argv[3].split()
tot = {a: collections.Counter() for a in arms[1:]}
for f in sorted(os.listdir(os.path.join(D, P, 'out'))):
    if not f.endswith('-off.npz'):
        continue
    stem = f[:-8]
    base = collections.Counter(str(x).replace('TOGCS: ', '') for x in np.load(os.path.join(D, P, 'out', f), allow_pickle=True)['ekf'])
    for a in arms[1:]:
        c = collections.Counter(str(x).replace('TOGCS: ', '') for x in np.load(os.path.join(D, P, 'out', stem + '-' + a + '.npz'), allow_pickle=True)['ekf'])
        if c != base:
            d = {k: c[k] - base[k] for k in set(c) | set(base) if c[k] != base[k]}
            print(P, a, stem, d)
            for k, v in d.items():
                import re
                tot[a][re.sub(r'IMU\d|MAG\d|\d+$', '#', k)] += v
for a in arms[1:]:
    print(P, a, 'total change from off:', dict(tot[a]))
