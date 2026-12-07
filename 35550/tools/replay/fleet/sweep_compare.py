#!/usr/bin/env python3
"""Compare four replay_fleet.py runs of the same log list for #35550:
master and the PR, each with the double and the single precision EKF.

- double: is every replayed XKF1 and XKF5 row, and every EKF3 message,
  identical between master and the PR?
- single: per log, the largest master-against-PR difference in position,
  velocity and attitude over the replayed cores, beside master's own
  double-against-single difference on the same log, which is the size of
  a rounding change.

usage: sweep_compare.py OUTROOT [--table per_log.tsv]
"""
import argparse
import collections
import math
import os
import sys

sys.path.insert(0, os.environ.get('LOG_ANALYZE', '.claude/skills/log-analyze'))
import replay_fleet  # noqa: E402
CACHE = os.environ.get('REPLAY_CACHE', os.path.expanduser('~/replay-cache'))

CLASSES = ((b'ArduCopter', 'Copter'), (b'ArduPlane', 'Plane'), (b'ArduRover', 'Rover'),
           (b'ArduSub', 'Sub'), (b'Blimp', 'Blimp'), (b'AP_Periph', 'Periph'))


def vehicle_class(path):
    with open(path, 'rb') as f:
        buf = f.read(8 << 20)
    for key, name in CLASSES:
        if key in buf:
            return name
    return 'unknown'


def same(a, b):
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return a == b


def rows_identical(ra, rb):
    ka = {(r['TimeUS'], r['C']): r for r in ra}
    kb = {(r['TimeUS'], r['C']): r for r in rb}
    if set(ka) != set(kb):
        return False, 'rows %d / %d' % (len(ka), len(kb))
    for k, x in ka.items():
        y = kb[k]
        for f in x:
            if not same(x[f], y.get(f)):
                return False, 'first at %.2f s, %s' % ((k[0] - min(ka)[0]) * 1e-6, f)
    return True, ''


def worst_diff(ra, rb):
    """Largest differences over matching XKF1 rows: |dP| m, |dV| m/s, roll/pitch deg, yaw deg."""
    kb = {(r['TimeUS'], r['C']): r for r in rb}
    w = [0.0, 0.0, 0.0, 0.0]
    matched = 0
    for x in ra:
        y = kb.get((x['TimeUS'], x['C']))
        # a short record carries only its leading fields
        if y is None or any(f not in x or f not in y for f in ('PN', 'PE', 'PD', 'Yaw')):
            continue
        matched += 1
        w[0] = max(w[0], math.sqrt(sum((x[f] - y[f]) ** 2 for f in ('PN', 'PE', 'PD'))))
        w[1] = max(w[1], math.sqrt(sum((x[f] - y[f]) ** 2 for f in ('VN', 'VE', 'VD'))))
        w[2] = max(w[2], abs(x['Roll'] - y['Roll']), abs(x['Pitch'] - y['Pitch']))
        w[3] = max(w[3], abs((x['Yaw'] - y['Yaw'] + 180.0) % 360.0 - 180.0))
    return w, matched


def ekf_msgs(r):
    return collections.Counter(line.split('EKF3', 1)[1].strip() for line in r.get('ekf', []))


def pct(s, p):
    s = sorted(s)
    return s[min(len(s) - 1, int(len(s) * p))] if s else float('nan')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('outroot')
    ap.add_argument('--table')
    args = ap.parse_args()
    runs = {}
    for name in ('master-double', 'pr-double', 'master-single', 'pr-single'):
        runs[name] = replay_fleet.load_run(os.path.join(args.outroot, name))
    logs = runs['master-double'][0]['logs']
    for name, (m, _) in runs.items():
        if m['logs'] != logs:
            raise SystemExit('%s ran another list' % name)

    classes = collections.Counter()
    hours = collections.Counter()
    failed = []
    dbl_same, dbl_diff = 0, []
    single = []
    for log in logs:
        r = {n: replay_fleet.load_pkl(runs[n][1][log]) for n in runs}
        bad = [n for n in runs if r[n] is None or r[n].get('rc') != 0 or not r[n].get('XKF1')]
        if bad:
            failed.append((log, ','.join(bad), r['master-double'] and r['master-double'].get('rc')))
            continue
        cls = vehicle_class(log)
        x = r['master-double']['XKF1']
        dur = (max(q['TimeUS'] for q in x) - min(q['TimeUS'] for q in x)) * 1e-6
        classes[cls] += 1
        hours[cls] += dur / 3600.0
        ok1, why1 = rows_identical(r['master-double']['XKF1'], r['pr-double']['XKF1'])
        ok5, why5 = rows_identical(r['master-double']['XKF5'], r['pr-double']['XKF5'])
        okm = ekf_msgs(r['master-double']) == ekf_msgs(r['pr-double'])
        if ok1 and ok5 and okm:
            dbl_same += 1
        else:
            dbl_diff.append((log, why1 or ('XKF5 ' + why5 if not ok5 else 'EKF3 messages')))
        wpr, npr = worst_diff(r['master-single']['XKF1'], r['pr-single']['XKF1'])
        wpc, npc = worst_diff(r['master-double']['XKF1'], r['master-single']['XKF1'])
        mpr = sum(((ekf_msgs(r['master-single']) - ekf_msgs(r['pr-single'])) +
                   (ekf_msgs(r['pr-single']) - ekf_msgs(r['master-single']))).values())
        mpc = sum(((ekf_msgs(r['master-double']) - ekf_msgs(r['master-single'])) +
                   (ekf_msgs(r['master-single']) - ekf_msgs(r['master-double']))).values())
        single.append(dict(log=log, cls=cls, dur=dur, pr=wpr, prec=wpc, mpr=mpr, mpc=mpc))

    print('logs %d: replayed by all four builds %d, failed %d' % (len(logs), len(logs) - len(failed), len(failed)))
    for cls, n in classes.most_common():
        print('  %-8s %4d logs, %.1f h' % (cls, n, hours[cls]))
    print('  total    %.1f h of replayed EKF time' % sum(hours.values()))
    print('\ndouble precision, master against the PR: identical %d of %d' % (dbl_same, dbl_same + len(dbl_diff)))
    for log, why in dbl_diff:
        print('  DIFFERS %s: %s' % (log, why))
    print('\nsingle precision: per-log worst difference over the replayed cores')
    print('  %-22s %10s %10s %10s   %10s %10s %10s' % ('', 'PR p50', 'p95', 'max', 'dbl/sgl p50', 'p95', 'max'))
    for i, (lab, unit) in enumerate((('position', 'm'), ('velocity', 'm/s'), ('roll/pitch', 'deg'), ('yaw', 'deg'))):
        a = [s['pr'][i] for s in single]
        b = [s['prec'][i] for s in single]
        print('  %-22s %10.3g %10.3g %10.3g   %10.3g %10.3g %10.3g' % (
            '%s (%s)' % (lab, unit), pct(a, .5), pct(a, .95), max(a), pct(b, .5), pct(b, .95), max(b)))
    over = [s for s in single if s['pr'][0] > s['prec'][0]]
    print('  logs where the PR moves position more than double->single does: %d of %d' % (len(over), len(single)))
    print('  logs whose EKF3 messages differ: PR %d, double->single %d' % (
        sum(1 for s in single if s['mpr']), sum(1 for s in single if s['mpc'])))
    print('\nlargest single-precision PR differences (position), with master double->single on the same log:')
    for s in sorted(single, key=lambda s: -s['pr'][0])[:15]:
        print('  %-60s %-6s %6.0fs  PR dP %.3g dV %.3g dYaw %.3g msgs %d | dbl/sgl dP %.3g dV %.3g dYaw %.3g msgs %d' % (
            os.path.relpath(s['log'], CACHE)[:60], s['cls'], s['dur'],
            s['pr'][0], s['pr'][1], s['pr'][3], s['mpr'], s['prec'][0], s['prec'][1], s['prec'][3], s['mpc']))
    if failed:
        print('\nnot replayed by every build:')
        for log, which, rc in failed:
            print('  %s: %s (master-double rc %s)' % (os.path.relpath(log, CACHE), which, rc))
    if args.table:
        with open(args.table, 'w') as f:
            f.write('\t'.join(('log', 'class', 'dur_s', 'pr_dP', 'pr_dV', 'pr_dRP', 'pr_dYaw', 'pr_msgs',
                               'prec_dP', 'prec_dV', 'prec_dRP', 'prec_dYaw', 'prec_msgs')) + '\n')
            for s in single:
                f.write('%s\t%s\t%.0f\t%s\t%d\t%s\t%d\n' % (
                    os.path.relpath(s['log'], CACHE), s['cls'], s['dur'],
                    '\t'.join('%.4g' % v for v in s['pr']), s['mpr'],
                    '\t'.join('%.4g' % v for v in s['prec']), s['mpc']))


if __name__ == '__main__':
    main()
