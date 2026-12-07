#!/usr/bin/env python3
"""One log across the four sweeps: the EKF3 messages that differ between
builds, where each replayed core's position first parts from master-double's,
and each core's horizontal velocity error to GPS.

usage: one_log.py OUTROOT SUBSTRING
"""
import collections
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
import replay_fleet  # noqa: E402
CACHE = os.environ.get('REPLAY_CACHE', os.path.expanduser('~/replay-cache'))

RUNS = ('master-double', 'pr-double', 'master-single', 'pr-single')
root, sub = sys.argv[1], sys.argv[2]
loaded = {n: replay_fleet.load_run(os.path.join(root, n)) for n in RUNS}
logs = [x for x in loaded['master-double'][0]['logs'] if sub in x]
if len(logs) != 1:
    raise SystemExit('%d logs match' % len(logs))
log = logs[0]
r = {n: replay_fleet.load_pkl(loaded[n][1][log]) for n in RUNS}
t0 = min(x['TimeUS'] for x in r['master-double']['XKF1'])
print(os.path.relpath(log, CACHE))
for n in RUNS:
    c = collections.Counter(line.split('EKF3', 1)[1].strip() for line in r[n]['ekf'])
    print('  %-14s %d EKF3 messages, %s' % (n, sum(c.values()), ', '.join('%s x%d' % kv for kv in c.most_common(6))))
ref = {(x['TimeUS'], x['C']): x for x in r['master-double']['XKF1']}
for n in RUNS[1:]:
    first = {}
    for x in r[n]['XKF1']:
        y = ref.get((x['TimeUS'], x['C']))
        if y is None or 'PN' not in x:
            continue
        d = ((x['PN'] - y['PN']) ** 2 + (x['PE'] - y['PE']) ** 2 + (x['PD'] - y['PD']) ** 2) ** 0.5
        for lim in (0.01, 1.0, 10.0):
            if d > lim and (x['C'], lim) not in first:
                first[(x['C'], lim)] = (x['TimeUS'] - t0) * 1e-6
    print('  %-14s position parts from master-double by 1 cm / 1 m / 10 m at: %s' % (n, '; '.join(
        'c%d %s' % (c - 100, '/'.join('%.1f' % first[(c, lim)] if (c, lim) in first else '-' for lim in (0.01, 1.0, 10.0)))
        for c in sorted(set(k[0] for k in first)))))
gps = replay_fleet.gps_rows(r['master-double'])
print('  GPS rows with a 3D fix: %d' % len(gps))
if gps:
    for n in RUNS:
        e = replay_fleet.gps_vel_err(r[n], gps)
        print('  %-14s velocity error to GPS p50/p95/max: %s' % (n, '; '.join(
            'c%d %.2f/%.2f/%.2f' % (c - 100, replay_fleet.pct(v, .5), replay_fleet.pct(v, .95), v[-1])
            for c, v in sorted(e.items()))))
