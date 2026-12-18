#!/usr/bin/env python3
"""FLIGHT_OPTIONS bit 4 evidence: with the yaw stick centred (and centred for the
previous HOLD_S), the attitude target's yaw is held in Loiter, Alt Hold and
Stabilize, so any movement of ATT.DesYaw there is the option rotating the target
for a fast EKF yaw correction. Alongside it, the EKF's own correction over the same
spans: its yaw change less the bias-corrected gyro turn.

usage: bit4_quiet.py LOG
"""
import sys

import numpy as np
from pymavlink import mavutil

HOLD_S = 3.0

m = mavutil.mavlink_connection(sys.argv[1], robust_parsing=True)
t0 = None
att, imu, xkf1, rcin, resets, armed = [], [], [], [], [], []
trim, dz = 1500.0, 20.0
landed = True
while True:
    x = m.recv_match(type=['ATT', 'IMU', 'XKF1', 'RCIN', 'PARM', 'EV'])
    if x is None:
        break
    tp = x.get_type()
    if tp == 'PARM':
        if x.Name == 'RC4_TRIM':
            trim = x.Value
        elif x.Name == 'RC4_DZ':
            dz = x.Value
        continue
    t = x.TimeUS * 1e-6
    if t0 is None:
        t0 = t
    t -= t0
    if tp == 'EV':
        if x.Id == 28:   # NOT_LANDED
            landed = False
        elif x.Id == 18:  # LAND_COMPLETE
            landed = True
        elif x.Id == 62:  # EKF_YAW_RESET
            resets.append(t)
    elif tp == 'ATT':
        att.append((t, x.Roll, x.Pitch, x.Yaw, x.DesYaw, 0 if landed else 1))
    elif tp == 'IMU' and x.I == 0:
        imu.append((t, x.GyrX, x.GyrY, x.GyrZ))
    elif tp == 'XKF1' and x.C == 0:
        xkf1.append((t, x.GY, x.GZ))
    elif tp == 'RCIN':
        rcin.append((t, x.C4))

att = np.array(att)
imu = np.array(imu)
xkf1 = np.array(xkf1)
rcin = np.array(rcin)
resets = np.array(resets)

# time since the yaw stick last left the deadzone, at each ATT sample
out = np.abs(rcin[:, 1] - trim) > dz
last_out = np.where(out, rcin[:, 0], -1e9)
last_out = np.maximum.accumulate(last_out)
since = att[:, 0] - np.interp(att[:, 0], rcin[:, 0], last_out)

flying = att[:, 5] > 0
quiet = flying & (since >= HOLD_S)

# earth-frame yaw rate from the bias-corrected gyros, integrated onto the ATT grid
roll = np.radians(np.interp(imu[:, 0], att[:, 0], att[:, 1]))
pitch = np.radians(np.interp(imu[:, 0], att[:, 0], att[:, 2]))
q = imu[:, 2] - np.radians(np.interp(imu[:, 0], xkf1[:, 0], xkf1[:, 1]))
r = imu[:, 3] - np.radians(np.interp(imu[:, 0], xkf1[:, 0], xkf1[:, 2]))
psi_dot = (q * np.sin(roll) + r * np.cos(roll)) / np.cos(pitch)
gyro_yaw = np.degrees(np.concatenate([[0], np.cumsum(0.5 * (psi_dot[1:] + psi_dot[:-1]) * np.diff(imu[:, 0]))]))
gyro_on_att = np.interp(att[:, 0], imu[:, 0], gyro_yaw)


def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


dyaw = wrap180(np.diff(att[:, 3]))
ddes = wrap180(np.diff(att[:, 4]))
dgyro = np.diff(gyro_on_att)
dt = np.diff(att[:, 0])
pair = quiet[1:] & quiet[:-1] & (dt < 0.25)
# drop steps that hold an EKF yaw reset, which the controller follows by design
for tr in resets:
    pair &= ~((att[:-1, 0] <= tr + 0.1) & (att[1:, 0] >= tr - 0.1))

n = int(pair.sum())
print("flying ATT samples %d, stick-quiet steps %d (%.0f s)" % (int(flying.sum()), n, dt[pair].sum()))
des_rate = ddes[pair] / dt[pair]
corr_rate = (dyaw[pair] - dgyro[pair]) / dt[pair]
turn_rate = dgyro[pair] / dt[pair]
print("  DesYaw moved:   total %+.2f deg, sum |step| %.2f deg, max %.2f deg/s, p99 %.2f deg/s" %
      (ddes[pair].sum(), np.abs(ddes[pair]).sum(), np.abs(des_rate).max(), np.percentile(np.abs(des_rate), 99)))
print("  EKF correction: total %+.2f deg, max %.2f deg/s, p99 %.2f deg/s, steps above 1 deg/s %d" %
      ((dyaw[pair] - dgyro[pair]).sum(), np.abs(corr_rate).max(), np.percentile(np.abs(corr_rate), 99),
       int(np.sum(np.abs(corr_rate) > 1.0))))
print("  vehicle turn:   total %+.2f deg, max %.2f deg/s" % (dgyro[pair].sum(), np.abs(turn_rate).max()))
# the target moves for two reasons with the stick quiet: the yaw shaping still slowing a commanded turn
# (target, estimate and gyro move together, correction ~0) and the option (target and estimate move,
# gyro does not). Fit the target's step on both.
corr = dyaw[pair] - dgyro[pair]
A = np.column_stack([corr, dgyro[pair]])
coef, *_ = np.linalg.lstsq(A, ddes[pair], rcond=None)
resid = ddes[pair] - A @ coef
print("  fit DesYaw step = %.2f x correction + %.2f x turn, residual rms %.3f deg" %
      (coef[0], coef[1], np.sqrt(np.mean(resid ** 2))))
# predicted absorbed part if the correction were spread evenly over the step: all of it above 1 deg/s
pred = np.sign(corr) * np.maximum(np.abs(corr) - 1.0 * dt[pair], 0.0)
fast = np.abs(corr) > 1.0 * dt[pair] + 0.1
print("  steps whose correction exceeds 1 deg/s by 0.1 deg: %d; their correction %+.2f deg, "
      "predicted absorbed %+.2f, target moved %+.2f, vehicle turned %+.2f" %
      (int(fast.sum()), corr[fast].sum(), pred[fast].sum(), ddes[pair][fast].sum(), dgyro[pair][fast].sum()))
slow_turn = np.abs(dgyro[pair] / dt[pair]) < 2.0
print("  of those, with the vehicle turning under 2 deg/s: %d; correction %+.2f, target %+.2f, turned %+.2f" %
      (int((fast & slow_turn).sum()), corr[fast & slow_turn].sum(), ddes[pair][fast & slow_turn].sum(),
       dgyro[pair][fast & slow_turn].sum()))
big = np.where(np.abs(des_rate) > 0.5)[0]
if len(big) and '-v' in sys.argv:
    print("  DesYaw steps above 0.5 deg/s with the stick quiet:")
    idx = np.where(pair)[0]
    for k in big[:20]:
        i = idx[k]
        print("    %.1f s  des %+.2f  yaw %+.2f  gyro %+.2f  corr %+.2f deg" %
              (att[i, 0], ddes[i], dyaw[i], dgyro[i], dyaw[i] - dgyro[i]))
