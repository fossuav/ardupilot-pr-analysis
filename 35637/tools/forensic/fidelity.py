import os
import collections, math, sys
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import replay_fleet as rf
D = os.environ.get('FORENSIC_DIR', '.')
for name in sys.argv[1:]:
    raw = open('%s/out/%s-flown.bin' % (D, name), 'rb').read()
    rf.WANT = ('XKF1', 'XKF5', 'XHGF', 'XYCS')
    # parse_bin keeps only C>=100 for XKF1; read the flight's rows by a second parse with the filter off
    orig = rf.REPLAY_CORE_OFFSET
    rf.REPLAY_CORE_OFFSET = -1
    r = rf.parse_bin('%s/out/%s-flown.bin' % (D, name))
    rf.REPLAY_CORE_OFFSET = orig
    k = collections.defaultdict(dict)
    for x in r['XKF1']:
        if 'VN' in x:
            k[x['C']][x['TimeUS']] = x
    out = []
    for c in (0, 1):
        f, p = k.get(c, {}), k.get(c + 100, {})
        common = sorted(set(f) & set(p))
        if not common:
            continue
        dv = max(math.sqrt(sum((f[t][a] - p[t][a]) ** 2 for a in ('VN', 'VE', 'VD'))) for t in common)
        dy = max(abs((f[t]['Yaw'] - p[t]['Yaw'] + 180) % 360 - 180) for t in common)
        first = next((t for t in common if math.sqrt(sum((f[t][a] - p[t][a]) ** 2 for a in ('VN', 'VE', 'VD'))) > 0.05), None)
        out.append('c%d rows %d/%d/%d max dV %.3f m/s dYaw %.2f deg first>0.05 %s' % (
            c, len(f), len(p), len(common), dv, dy, '-' if first is None else '%.1fs' % ((first - common[0]) * 1e-6)))
    print(name, '|', ' | '.join(out), '| XHGF', len(r['XHGF']), 'XYCS', len(r['XYCS']))
