import math, os, sys
from pymavlink import mavutil
H = sys.argv[1]
print('run      drift during / after (m)  EKF north vel error max during (m/s)  peak SV  messages')
for e in (2, 5):
    for o in ('off', 'b4', 'sg', 'sa'):
        p = '%s/%s-%d/logs/00000001.BIN' % (H, o, e)
        if not os.path.exists(p):
            continue
        m = mavutil.mavlink_connection(p)
        t_on = t_off = None
        sim = []
        ekf = []
        sv = 0.0
        notes = []
        while True:
            x = m.recv_match(type=['PARM', 'SIM', 'XKF1', 'XKF4', 'MSG'])
            if x is None:
                break
            t = x.TimeUS * 1e-6
            k = x.get_type()
            if k == 'PARM' and x.Name == 'SIM_GPS1_VERR_X':
                if x.Value != 0 and t_on is None:
                    t_on = t
                elif x.Value == 0 and t_on is not None and t_off is None:
                    t_off = t
            elif k == 'SIM':
                sim.append((t, x.Lat, x.Lng))
            elif k == 'XKF1' and x.C == 0:
                ekf.append((t, x.VN))
            elif k == 'XKF4' and x.C == 0 and t_on is not None and t <= (t_off or t) + 15:
                sv = max(sv, x.SV)
            elif k == 'MSG' and t_on is not None and t <= (t_off or t) + 15:
                if any(s in x.Message.lower() for s in ('glitch', 'failsafe', 'lane', 'variance', 'reset')):
                    notes.append('%.1f %s' % (t - t_on, x.Message[:28]))
        if t_on is None or not sim:
            print('%s-%d: no step' % (o, e)); continue
        t_off = t_off or t_on + 20
        def pos(t):
            s = min(sim, key=lambda r: abs(r[0] - t))
            return s[1], s[2]
        la0, lo0 = pos(t_on)
        def dist(la, lo):
            return math.hypot((la - la0) * 111319.5, (lo - lo0) * 111319.5 * math.cos(math.radians(la0)))
        during = max(dist(la, lo) for t, la, lo in sim if t_on <= t <= t_off)
        after = max(dist(la, lo) for t, la, lo in sim if t_off < t <= t_off + 15)
        # true north velocity from the SIM positions
        sim_v = []
        for (t1, a1, b1), (t2, a2, b2) in zip(sim, sim[1:]):
            if t2 > t1:
                sim_v.append(((t1 + t2) / 2, (a2 - a1) * 111319.5 / (t2 - t1)))
        def vtrue(t):
            return min(sim_v, key=lambda r: abs(r[0] - t))[1]
        verr = max(abs(vn - vtrue(t)) for t, vn in ekf if t_on <= t <= t_off)
        print('%-4s %d m/s  %5.1f / %5.1f              %5.2f                              %5.2f   %s' % (o, e, during, after, verr, sv, '; '.join(notes[:4])))
