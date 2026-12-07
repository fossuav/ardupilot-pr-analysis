#!/usr/bin/env python3
"""Size of the master-against-PR differences in the double precision sweep,
and the flight time of the fleet counted from gaps under 1 s between replayed
XKF1 rows (a few logs have time jumps that make first-to-last meaningless).

usage: double_detail.py OUTROOT [--detail N]
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay_fleet  # noqa: E402
CACHE = os.environ.get('REPLAY_CACHE', os.path.expanduser('~/replay-cache'))
from sweep_compare import worst_diff, ekf_msgs, vehicle_class, pct  # noqa: E402


def flight_s(rows):
    c0 = min(r['C'] for r in rows)
    ts = [r['TimeUS'] for r in rows if r['C'] == c0]
    return sum((b - a) * 1e-6 for a, b in zip(ts, ts[1:]) if 0 < b - a < 1000000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('outroot')
    ap.add_argument('--detail', type=int, default=12)
    args = ap.parse_args()
    md, fmd = replay_fleet.load_run(os.path.join(args.outroot, 'master-double'))
    _, fpd = replay_fleet.load_run(os.path.join(args.outroot, 'pr-double'))
    _, fms = replay_fleet.load_run(os.path.join(args.outroot, 'master-single'))
    hours = collections.Counter()
    nlog = collections.Counter()
    res = []
    for log in md['logs']:
        a, b, s = (replay_fleet.load_pkl(f[log]) for f in (fmd, fpd, fms))
        if not a or not b or a.get('rc') or b.get('rc') or not a.get('XKF1'):
            continue
        cls = vehicle_class(log)
        hours[cls] += flight_s(a['XKF1']) / 3600.0
        nlog[cls] += 1
        w, _ = worst_diff(a['XKF1'], b['XKF1'])
        ma, mb = ekf_msgs(a), ekf_msgs(b)
        ws = None
        if s and not s.get('rc') and s.get('XKF1'):
            ws, _ = worst_diff(a['XKF1'], s['XKF1'])
        res.append(dict(log=log, cls=cls, w=w, ws=ws, only_m=ma - mb, only_p=mb - ma))
    for cls in nlog:
        print('%-8s %4d logs %7.1f h' % (cls, nlog[cls], hours[cls]))
    print('total    %4d logs %7.1f h' % (sum(nlog.values()), sum(hours.values())))
    diff = [r for r in res if any(v > 0 for v in r['w']) or r['only_m'] or r['only_p']]
    print('\ndouble, master against PR: %d of %d logs differ' % (len(diff), len(res)))
    for i, (lab, unit) in enumerate((('position', 'm'), ('velocity', 'm/s'), ('roll/pitch', 'deg'), ('yaw', 'deg'))):
        v = [r['w'][i] for r in diff]
        print('  %-11s %-4s over the differing logs: p50 %.3g  p90 %.3g  p99 %.3g  max %.3g' % (
            lab, unit, pct(v, .5), pct(v, .9), pct(v, .99), max(v)))
    for lim in (1e-3, 1e-2, 0.1, 1.0):
        print('  logs with a position difference over %g m: %d' % (lim, sum(1 for r in diff if r['w'][0] > lim)))
    msg = [r for r in diff if r['only_m'] or r['only_p']]
    print('  logs whose EKF3 messages differ: %d' % len(msg))
    print('\nlargest double-precision differences, with master double->single on the same log:')
    for r in sorted(diff, key=lambda r: -r['w'][0])[:args.detail]:
        print('  %-58s %-6s dP %.3g dV %.3g dYaw %.3g | dbl->sgl dP %s' % (
            os.path.relpath(r['log'], CACHE)[:58], r['cls'], r['w'][0], r['w'][1], r['w'][3],
            '-' if r['ws'] is None else '%.3g' % r['ws'][0]))
        for m, k in list(r['only_m'].items())[:4]:
            print('      master only x%d: %s' % (k, m))
        for m, k in list(r['only_p'].items())[:4]:
            print('      PR only x%d: %s' % (k, m))


main()
