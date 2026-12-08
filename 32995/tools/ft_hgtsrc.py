"""Which height source drifted: GPS altitude against GPS Doppler climb
integrated, the baro and the EKF (core 0), every 10 s over a window, all
relative to its start, with the receiver's VAcc. Doppler velocity is far
better than a receiver's altitude, so where the integrated climb and the
baro agree and GPS altitude does not, GPS altitude is the one that moved.
Ends with the start-to-end distance, for a log that lands where it took off.

usage: python3 ft_hgtsrc.py LOG.BIN FROM TO   (log_extract.py's seconds)
"""
import math
import sys

from pymavlink import mavutil

log, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
m = mavutil.mavlink_connection(log)
first = None
gps = []
baro = []
ekf = []
vacc = {}
while True:
    msg = m.recv_match(type=['GPS', 'GPA', 'BARO', 'XKF1'])
    if msg is None:
        break
    t = msg.TimeUS * 1e-6
    if first is None:
        first = t
    t -= first
    if t < t0 or t > t1:
        continue
    typ = msg.get_type()
    if typ == 'GPS' and msg.I == 0:
        gps.append((t, msg.Alt, msg.VZ, msg.Lat, msg.Lng))
    elif typ == 'GPA' and msg.I == 0:
        vacc[round(t, 1)] = msg.VAcc
    elif typ == 'BARO' and msg.I == 0:
        baro.append((t, msg.Alt))
    elif typ == 'XKF1' and msg.C == 0:
        ekf.append((t, -msg.PD))


def at(series, t):
    return min(series, key=lambda r: abs(r[0] - t))


# GPS VZ is NED, positive down
integ = [(gps[0][0], 0.0)]
for (ta, _, vza, _, _), (tb, _, vzb, _, _) in zip(gps, gps[1:]):
    integ.append((tb, integ[-1][1] - 0.5 * (vza + vzb) * (tb - ta)))

g0 = gps[0][1]
b0 = at(baro, gps[0][0])[1]
e0 = at(ekf, gps[0][0])[1]
print(f"{'t':>7} {'GPSalt':>7} {'Doppler':>8} {'baro':>7} {'EKF':>7} {'VAcc':>5}   (relative to t={gps[0][0]:.1f})")
t = gps[0][0]
while t <= gps[-1][0]:
    g = at(gps, t)
    va = vacc.get(round(g[0], 1), float('nan'))
    print(f"{t:7.1f} {g[1]-g0:7.2f} {at(integ, t)[1]:8.2f} {at(baro, t)[1]-b0:7.2f} "
          f"{at(ekf, t)[1]-e0:7.2f} {va:5.2f}")
    t += 10.0

la0, lo0 = gps[0][3], gps[0][4]
la1, lo1 = gps[-1][3], gps[-1][4]
dn = (la1 - la0) * 111319.5
de = (lo1 - lo0) * 111319.5 * math.cos(math.radians(la0))
print(f"\nstart-to-end horizontal distance {math.hypot(dn, de):.1f} m")
print(f"end: GPS {gps[-1][1]-g0:+.2f} m, Doppler {integ[-1][1]:+.2f} m, "
      f"baro {baro[-1][1]-b0:+.2f} m, EKF {ekf[-1][1]-e0:+.2f} m")
