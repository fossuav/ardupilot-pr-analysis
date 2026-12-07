#!/usr/bin/env python3
"""Fleet-wide estimate quality against GPS for the four sweeps: per log with a
3D-fix GPS, each replayed core's p95 horizontal velocity error to GPS. Compares
the PR with master in single precision, beside master double against single.

usage: gps_quality.py OUTROOT
"""
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
import replay_fleet  # noqa: E402
CACHE = os.environ.get('REPLAY_CACHE', os.path.expanduser('~/replay-cache'))

RUNS = ('master-double', 'pr-double', 'master-single', 'pr-single')
root = sys.argv[1]
loaded = {n: replay_fleet.load_run(os.path.join(root, n)) for n in RUNS}
pairs = {('master-single', 'pr-single'): [], ('master-double', 'master-single'): [],
         ('master-double', 'pr-double'): []}
nlogs = 0
for log in loaded['master-double'][0]['logs']:
    r = {n: replay_fleet.load_pkl(loaded[n][1][log]) for n in RUNS}
    if any(x is None or x.get('rc') or not x.get('XKF1') for x in r.values()):
        continue
    gps = replay_fleet.gps_rows(r['master-double'])
    if len(gps) < 50:
        continue
    nlogs += 1
    err = {n: replay_fleet.gps_vel_err(r[n], gps) for n in RUNS}
    for (a, b), out in pairs.items():
        for c in set(err[a]) & set(err[b]):
            out.append((log, c, replay_fleet.pct(err[a][c], .95), replay_fleet.pct(err[b][c], .95)))
print('logs with GPS (50+ 3D-fix rows) replayed by all four builds: %d' % nlogs)
for (a, b), out in pairs.items():
    d = sorted(y - x for _, _, x, y in out)
    print('\n%s -> %s, %d log-cores, change in p95 horizontal velocity error to GPS:' % (a, b, len(d)))
    print('  sum %+.2f m/s over sum %.1f; median %+.4f; worse by > 0.05: %d, by > 0.2: %d; better by > 0.05: %d, by > 0.2: %d'
          % (sum(d), sum(x for _, _, x, _ in out), d[len(d) // 2] if d else 0,
             sum(1 for v in d if v > 0.05), sum(1 for v in d if v > 0.2),
             sum(1 for v in d if v < -0.05), sum(1 for v in d if v < -0.2)))
    for log, c, x, y in sorted(out, key=lambda t: -abs(t[3] - t[2]))[:12]:
        if abs(y - x) > 0.05:
            print('    %-64s c%d %.2f -> %.2f' % (os.path.relpath(log, CACHE)[:64], c - 100, x, y))
