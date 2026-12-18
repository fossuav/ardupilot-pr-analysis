import collections, os, sys
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import replay_fleet as rf
rf.WANT = ('RGPI', 'XKF1', 'XKF5')
for label, paths in (a.split('=', 1) for a in sys.argv[1:]):
    c = collections.Counter()
    for p in paths.split('+'):
        try:
            r = rf.parse_bin(p)
        except Exception as ex:
            c['ERR'] += 1
            continue
        for x in r['RGPI']:
            if x.get('I', 0) == 0 and 'Lg' in x:
                c[round(x['Lg'], 3)] += 1
            elif x.get('I', 0) == 0:
                c[tuple(sorted(k for k in x if k not in ('TimeUS',)))] += 1
                break
    print(label, dict(c.most_common(4)))
