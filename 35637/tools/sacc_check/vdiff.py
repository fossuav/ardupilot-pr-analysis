import collections, os
import numpy as np
D = os.path.join(os.environ.get('FORENSIC_DIR', '.'), 'ab', 'out')
names = sorted({f.rsplit('-', 1)[0] for f in os.listdir(D) if f.endswith('.npz')})
tot = collections.defaultdict(list)
for n in names:
    arms = {}
    for a in ('off', 'b8', 'sg', 'sa'):
        p = os.path.join(D, '%s-%s.npz' % (n, a))
        if os.path.exists(p):
            arms[a] = np.load(p, allow_pickle=True)['x1']
    if len(arms) < 4 or len(arms['off']) == 0:
        continue
    off = {(int(t), int(c)): v for t, c, *v in arms['off']}
    for a in ('b8', 'sg', 'sa'):
        d = [np.linalg.norm(np.array(v) - np.array(off[(int(t), int(c))])) for t, c, *v in arms[a] if (int(t), int(c)) in off]
        tot[a].append((max(d) if d else 0.0, n))
for a in ('b8', 'sg', 'sa'):
    v = sorted(tot[a], reverse=True)
    moved = sum(1 for m, n in v if m > 0)
    print('%s: %d of %d logs move at all; largest %s' % (a, moved, len(v), ', '.join('%.3f %s' % x for x in v[:4])))
