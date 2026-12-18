import os
import bisect, collections, math, sys
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import replay_fleet as rf
D = os.environ.get('FORENSIC_DIR', '.')

def dec(v):
    return v.decode(errors='replace').rstrip('\0') if isinstance(v, bytes) else v

def flight(name, want=('ATT', 'RCIN', 'PARM', 'MODE', 'IMU', 'GPS', 'EV', 'MSG', 'XKF1', 'XKF5')):
    rf.WANT = tuple(want)
    return rf.parse_bin('%s/logs/%s.bin' % (D, name))

def replay_bin(name, tag, want=('XKF1', 'XKF4', 'XKF5')):
    rf.WANT = tuple(want)
    return rf.parse_bin('%s/out/%s-%s.bin' % (D, name, tag))

def params(r):
    p = {}
    for x in r['PARM']:
        n = dec(x.get('Name', ''))
        if n and n not in p:
            p[n] = x.get('Value')
    return p

def xhgf(name, tag):
    rows = []
    for line in open('%s/out/%s-%s.txt' % (D, name, tag), errors='replace'):
        if not line.startswith('XHGF,'):
            continue
        f = line.strip().split(',')
        if len(f) < 18:
            continue
        rows.append(dict(t=int(f[1]), C=int(f[2]), VTR=float(f[3]), ANE=float(f[4]), AD=float(f[5]),
                         IN=float(f[6]), IE=float(f[7]), ID=float(f[8]), LE=float(f[9]), LZ=float(f[10]),
                         BI=int(f[11]), CH=int(f[12]), SK=int(f[13]), OB=int(f[14]), VO=int(f[15]), IM=int(f[16])))
    return rows

def xycs(name, tag='flown'):
    rows = collections.defaultdict(list)
    for line in open('%s/out/%s-%s.txt' % (D, name, tag), errors='replace'):
        if not line.startswith('XYCS,'):
            continue
        f = line.strip().split(',')
        if len(f) < 5:
            continue
        rows[int(f[2])].append((int(f[1]), float(f[3]), float(f[4])))
    return rows

def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(len(v) * p))] if v else float('nan')

def armed_windows(r):
    """(start, end) TimeUS of each armed period from EV 10/11."""
    ev = sorted((x['TimeUS'], x['Id']) for x in r['EV'] if 'Id' in x)
    out, start = [], None
    # a log that starts armed (LOG_DISARMED 0) has its disarm with no arm before it
    first = next((i for t, i in ev if i in (10, 11)), None)
    if first == 11:
        start = 0
    for t, i in ev:
        if i == 10 and start is None:
            start = t
        elif i == 11 and start is not None:
            out.append((start, t)); start = None
    if start is not None:
        out.append((start, 1 << 62))
    return out

def in_windows(t, wins):
    return any(a <= t <= b for a, b in wins)

def interp(ts, vs, t):
    i = bisect.bisect_left(ts, t)
    if i <= 0 or i >= len(ts):
        return None
    t0, t1 = ts[i - 1], ts[i]
    if t1 - t0 > 500000:
        return None
    w = (t - t0) / (t1 - t0)
    return vs[i - 1] + (vs[i] - vs[i - 1]) * w
