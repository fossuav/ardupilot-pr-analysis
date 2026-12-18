"""#35649 forensic: the primary core's yaw corrections, what FLIGHT_OPTIONS bit 4 absorbs, and
what the vehicle did, against the flight's own attitude target and gyro."""
import os
import math, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
FLOWN_MAX_RADS = math.radians(1.0)
HOLD_MODES = {2: 'ALT_HOLD', 5: 'LOITER', 16: 'POSHOLD', 6: 'RTL', 9: 'LAND', 17: 'BRAKE'}

def wrap180(d):
    return (d + 180.0) % 360.0 - 180.0

for name in sys.argv[1:]:
    fl = flight(name, want=('ATT', 'RCIN', 'PARM', 'MODE', 'IMU', 'EV', 'MSG', 'XKF1', 'XKF5'))
    p = params(fl)
    arm = armed_windows(fl)
    bit4 = int(p.get('FLIGHT_OPTIONS', 0)) & 16
    rb = replay_bin(name, 'flown', want=('XKF1', 'XKF4', 'XKF5'))
    pi_rows = sorted((x['TimeUS'], int(x['PI'])) for x in rb['XKF4'] if x.get('C', 0) >= 100 and 'PI' in x)
    pi_t = [t for t, _ in pi_rows]
    def primary(t):
        i = bisect.bisect_right(pi_t, t) - 1
        return pi_rows[i][1] if i >= 0 else 0
    ycs = xycs(name)
    # the AHRS series: the primary core's per-step correction, a new series on a primary change
    steps = []  # (t, c_rad, absorbed_rad)
    allrows = sorted((t, core, s, yc) for core, rows in ycs.items() for t, s, yc in rows)
    last_t = {}
    prev_core = None
    for t, core, s, yc in allrows:
        pc = primary(t)
        lt = last_t.get(core)
        last_t[core] = t
        if core != pc or lt is None:
            continue
        if prev_core is not None and pc != prev_core:
            prev_core = pc
            continue
        prev_core = pc
        dt = (t - lt) * 1e-6
        fm = FLOWN_MAX_RADS * dt
        absorbed = yc - max(-fm, min(fm, yc))
        steps.append((t, yc, absorbed))
    st = [s for s in steps if in_windows(s[0], arm)]
    tot = sum(abs(c) for _, c, _ in st)
    ab = sum(abs(a) for _, _, a in st)
    net_ab = sum(a for _, _, a in st)
    net_c = sum(c for _, c, _ in st)
    armed_s = sum(min(b, st[-1][0]) - a for a, b in arm if st) * 1e-6 if st else 0
    print('=' * 100)
    print('%s: FLIGHT_OPTIONS bit 4 %s; armed %.0f s; primary-core yaw corrections %.1f deg in all (net %+.1f), %.1f deg of it faster than 1 deg/s (net %+.1f): %.2f deg/min absorbed%s' % (
        name, 'ON' if bit4 else 'off', armed_s, math.degrees(tot), math.degrees(net_c), math.degrees(ab), math.degrees(net_ab),
        math.degrees(ab) / max(1e-6, armed_s / 60), '' if bit4 else ' had it been on'))
    # largest 5 s windows
    ts = [s[0] for s in st]
    wins = []
    for i, (t, c, a) in enumerate(st):
        j = bisect.bisect_left(ts, t + 5e6)
        wins.append((abs(sum(x[2] for x in st[i:j])), t))
    wins.sort(reverse=True)
    chosen = []
    for v, t in wins:
        if all(abs(t - u) > 5e6 for u in chosen):
            chosen.append(t)
        if len(chosen) == 3:
            break
    t0 = fl['ATT'][0]['TimeUS'] if fl['ATT'] else 0
    print('   largest absorbed in 5 s: %s' % ', '.join('%.1f deg at %.1f s' % (math.degrees(abs(sum(x[2] for x in st if t <= x[0] < t + 5e6))), (t - t0) * 1e-6) for t in chosen))
    # stick-centred hold segments in a heading-holding mode, no primary change
    yaw_ch = int(p.get('RCMAP_YAW', 4))
    trim, dz = p.get('RC%d_TRIM' % yaw_ch, 1500), p.get('RC%d_DZ' % yaw_ch, 20)
    rc = [(x['TimeUS'], x.get('C%d' % yaw_ch)) for x in fl['RCIN'] if x.get('C%d' % yaw_ch) is not None]
    rc_t = [t for t, _ in rc]
    modes = sorted((x['TimeUS'], int(x.get('ModeNum', x.get('Mode', -1)))) for x in fl['MODE'])
    mode_t = [t for t, _ in modes]
    def mode_at(t):
        i = bisect.bisect_right(mode_t, t) - 1
        return modes[i][1] if i >= 0 else -1
    def centred(t):
        i = bisect.bisect_right(rc_t, t) - 1
        return i >= 0 and abs(rc[i][1] - trim) <= dz
    att = [x for x in fl['ATT'] if 'DesYaw' in x and in_windows(x['TimeUS'], arm)]
    imu = [x for x in fl['IMU'] if x.get('I', 0) == 0 and 'GyrZ' in x and 'TimeUS' in x]
    imu_t = [x['TimeUS'] for x in imu]
    x1 = {}
    for x in rb['XKF1']:
        if x.get('C', 0) >= 100 and 'GZ' in x:
            x1.setdefault(x['C'] - 100, []).append(x)
    def bias(t):
        rows = x1.get(primary(t), [])
        tt = [x['TimeUS'] for x in rows]
        i = bisect.bisect_right(tt, t) - 1
        return (math.radians(rows[i]['GY']), math.radians(rows[i]['GZ'])) if i >= 0 else (0.0, 0.0)
    att_t = [x['TimeUS'] for x in att]
    # a hold starts 2 s after the yaw stick centres, as the shaped yaw rate decays after a
    # release, and needs the vehicle near level, where nothing else moves the target heading
    since_centred = {}
    last_off = None
    for x in att:
        t = x['TimeUS']
        if not centred(t):
            last_off = t
        since_centred[t] = (t - last_off) if last_off is not None else 1e12
    segs, cur = [], []
    for x in att:
        t = x['TimeUS']
        ok = (centred(t) and mode_at(t) in HOLD_MODES and since_centred[t] >= 2e6
              and abs(x['Roll']) < 10 and abs(x['Pitch']) < 10)
        if ok and cur and primary(t) == primary(cur[0]['TimeUS']):
            cur.append(x)
        else:
            if len(cur) > 1 and (cur[-1]['TimeUS'] - cur[0]['TimeUS']) >= 2e6:
                segs.append(cur)
            cur = [x] if ok else []
    if len(cur) > 1 and (cur[-1]['TimeUS'] - cur[0]['TimeUS']) >= 2e6:
        segs.append(cur)
    rows = []
    for seg in segs:
        ta, tb = seg[0]['TimeUS'], seg[-1]['TimeUS']
        ddes = sum(wrap180(b['DesYaw'] - a['DesYaw']) for a, b in zip(seg, seg[1:]))
        dyaw = sum(wrap180(b['Yaw'] - a['Yaw']) for a, b in zip(seg, seg[1:]))
        A = math.degrees(sum(a for t, c, a in st if ta < t <= tb))
        C = math.degrees(sum(c for t, c, a in st if ta < t <= tb))
        # physical turn about the vertical from the bias-corrected gyro
        i0, i1 = bisect.bisect_left(imu_t, ta), bisect.bisect_left(imu_t, tb)
        P = 0.0
        for k in range(i0, max(i0, i1 - 1)):
            g, gn = imu[k], imu[k + 1]
            j = min(bisect.bisect_left(att_t, g['TimeUS']), len(att) - 1)
            roll, pitch = math.radians(att[j]['Roll']), math.radians(att[j]['Pitch'])
            by, bz = bias(g['TimeUS'])
            q, r = g['GyrY'] - by, g['GyrZ'] - bz
            P += math.degrees((q * math.sin(roll) + r * math.cos(roll)) / max(0.2, math.cos(pitch))) * (gn['TimeUS'] - g['TimeUS']) * 1e-6
        rows.append(dict(ta=ta, dur=(tb - ta) * 1e-6, ddes=ddes, dyaw=dyaw, A=A, C=C, P=P))
    if not rows:
        print('   no stick-centred hold of 2 s or more in a heading-holding mode')
        continue
    S = lambda k: sum(r[k] for r in rows)
    Sa = lambda k: sum(abs(r[k]) for r in rows)
    print('   %d stick-centred holds, %.0f s in all (%s)' % (len(rows), S('dur'), ', '.join(sorted(set(HOLD_MODES[mode_at(r['ta'])] for r in rows)))))
    # identity checks
    err_id = [r['dyaw'] - (r['P'] + r['C']) for r in rows]
    print('   check: estimate change = gyro turn + correction, residual p50 %.2f p95 %.2f deg (per hold, |.|)' % (
        pct([abs(e) for e in err_id], 0.5), pct([abs(e) for e in err_id], 0.95)))
    err_t = [r['ddes'] - (r['A'] if bit4 else 0.0) for r in rows]
    print('   check: target change = absorbed%s, residual p50 %.2f p95 %.2f deg; target moved %.1f deg in all, absorbed %.1f' % (
        '' if bit4 else ' (0 with the bit off)', pct([abs(e) for e in err_t], 0.5), pct([abs(e) for e in err_t], 0.95),
        Sa('ddes'), Sa('A')))
    # what the vehicle did
    flown = [r['C'] - r['A'] for r in rows]
    print('   in the holds: corrections %.1f deg (|.| summed; fast %.1f, slow %.1f), vehicle turned %.1f deg; heading error at the ends p95 %.1f deg' % (
        Sa('C'), Sa('A'), sum(abs(f) for f in flown), Sa('P'), pct([abs(r['dyaw'] - r['ddes']) for r in rows], 0.95)))
    # regression of the physical turn on the correction, and on the flown part
    def fit(xs, ys):
        sxx = sum(x * x for x in xs)
        return sum(x * y for x, y in zip(xs, ys)) / sxx if sxx else float('nan')
    # the turn against the fast and slow parts together (least squares, no intercept)
    fa, sl, pp = [r['A'] for r in rows], flown, [r['P'] for r in rows]
    a11, a12, a22 = sum(x * x for x in fa), sum(x * y for x, y in zip(fa, sl)), sum(y * y for y in sl)
    b1, b2 = sum(x * z for x, z in zip(fa, pp)), sum(y * z for y, z in zip(sl, pp))
    det = a11 * a22 - a12 * a12
    if abs(det) > 1e-9:
        kf, ks = (b1 * a22 - b2 * a12) / det, (a11 * b2 - a12 * b1) / det
        print('   vehicle turn per degree of correction, fitted jointly: fast (absorbed) part %+.2f, slow (flown) part %+.2f  [absorbing predicts 0 and -1; flying it all -1 and -1]' % (kf, ks))
    else:
        print('   too little fast correction in the holds to fit its part')
    big = sorted(rows, key=lambda r: -abs(r['A']))[:4]
    for r in big:
        print('     hold at %.1f s for %.1f s: correction %+.2f (fast %+.2f), target moved %+.2f, estimate %+.2f, vehicle turned %+.2f deg' % (
            (r['ta'] - t0) * 1e-6, r['dur'], r['C'], r['A'], r['ddes'], r['dyaw'], r['P']))
