#!/usr/bin/env python3
"""Double precision, master against the PR, over every log both replayed:
bit-identical count, and the largest differences in any XKF1/XKF5 field
relative to that field's range on the log, with and without one named log."""
import math
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay_fleet  # noqa: E402
from sweep_compare import rows_identical, worst_diff, ekf_msgs  # noqa: E402

root, skip = sys.argv[1], sys.argv[2]
md, fa = replay_fleet.load_run(os.path.join(root, 'master-double'))
_, fb = replay_fleet.load_run(os.path.join(root, 'pr-double'))
n = ident = 0
worst = [0.0] * 4
rel = []
for log in md['logs']:
    a, b = replay_fleet.load_pkl(fa[log]), replay_fleet.load_pkl(fb[log])
    if not a or not b or a.get('rc') or b.get('rc') or not a.get('XKF1'):
        continue
    n += 1
    ok = all(rows_identical(a[t], b[t])[0] for t in ('XKF1', 'XKF5')) and ekf_msgs(a) == ekf_msgs(b)
    if ok:
        ident += 1
        continue
    if skip in log:
        continue
    w, _ = worst_diff(a['XKF1'], b['XKF1'])
    worst = [max(x, y) for x, y in zip(worst, w)]
    # largest difference in any field, as a fraction of that field's largest magnitude on the log
    r = 0.0
    for t in ('XKF1', 'XKF5'):
        kb = {(x['TimeUS'], x['C']): x for x in b[t]}
        scale = {}
        for x in a[t]:
            for f, v in x.items():
                if isinstance(v, float) and not math.isnan(v):
                    scale[f] = max(scale.get(f, 0.0), abs(v))
        for x in a[t]:
            y = kb.get((x['TimeUS'], x['C']))
            if y is None:
                continue
            for f, v in x.items():
                if f in ('TimeUS', 'C') or f not in y or not isinstance(v, float) or math.isnan(v):
                    continue
                if scale.get(f):
                    r = max(r, abs(v - y[f]) / scale[f])
    rel.append(r)
rel.sort()
print('double: %d logs replayed by both, %d bit-identical in every XKF1/XKF5 field and EKF3 message' % (n, ident))
print('the other %d, without the lane-switching log: max dP %.3g m, dV %.3g m/s, roll/pitch %.3g deg, yaw %.3g deg'
      % (n - ident - 1, *worst))
print('  largest field difference as a fraction of the field\'s range: p50 %.2g p90 %.2g max %.2g'
      % (rel[len(rel) // 2], rel[int(len(rel) * .9)], rel[-1]))
