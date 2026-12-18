#!/usr/bin/env python3
"""After each in-flight yaw alignment: how far the EKF yaw moved, how far the
vehicle actually turned (bias-corrected gyros, earth-frame yaw rate), and how far
the attitude target moved, with the yaw stick's deflection over the window.

usage: yaw_after_takeoff.py LOG [window_s]
"""
import math
import sys

import numpy as np
from pymavlink import mavutil

log = sys.argv[1]
win = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0

m = mavutil.mavlink_connection(log, robust_parsing=True)
t0 = None
att, imu, xkf1, rcin, msgs, ang = [], [], [], [], [], []
trim, dz = 1500.0, 20.0
while True:
    x = m.recv_match(type=['ATT', 'IMU', 'XKF1', 'RCIN', 'MSG', 'PARM', 'ANG'])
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
    if tp == 'ATT':
        att.append((t, x.Roll, x.Pitch, x.Yaw, x.DesYaw))
    elif tp == 'ANG':
        ang.append((t, x.Yaw, x.DesYaw))
    elif tp == 'IMU' and x.I == 0:
        imu.append((t, x.GyrX, x.GyrY, x.GyrZ))
    elif tp == 'XKF1' and x.C == 0:
        xkf1.append((t, x.Yaw, x.GX, x.GY, x.GZ))
    elif tp == 'RCIN':
        rcin.append((t, x.C4))
    elif tp == 'MSG' and 'in-flight yaw alignment complete' in x.Message:
        msgs.append(t)

att = np.array(att)
imu = np.array(imu)
xkf1 = np.array(xkf1)
rcin = np.array(rcin)
ang = np.array(ang)


def unwrap_deg(a):
    return np.degrees(np.unwrap(np.radians(a)))


def rate_hz(arr, a, b):
    s = arr[(arr[:, 0] >= a) & (arr[:, 0] <= b)]
    return (len(s) - 1) / (b - a) if len(s) > 1 else 0.0


for ta in msgs:
    a, b = ta + 0.1, ta + 0.1 + win
    # earth-frame yaw rate from body rates less the EKF's gyro bias, with ATT roll/pitch interpolated
    s = imu[(imu[:, 0] >= a) & (imu[:, 0] <= b)]
    roll = np.radians(np.interp(s[:, 0], att[:, 0], att[:, 1]))
    pitch = np.radians(np.interp(s[:, 0], att[:, 0], att[:, 2]))
    bx = np.radians(np.interp(s[:, 0], xkf1[:, 0], xkf1[:, 2]))
    by = np.radians(np.interp(s[:, 0], xkf1[:, 0], xkf1[:, 3]))
    bz = np.radians(np.interp(s[:, 0], xkf1[:, 0], xkf1[:, 4]))
    q = s[:, 2] - by
    r = s[:, 3] - bz
    psi_dot = (q * np.sin(roll) + r * np.cos(roll)) / np.cos(pitch)
    turned = np.degrees(np.trapezoid(psi_dot, s[:, 0]))
    # cumulative turn trace, for the largest excursion
    cum = np.degrees(np.concatenate([[0], np.cumsum(0.5 * (psi_dot[1:] + psi_dot[:-1]) * np.diff(s[:, 0]))]))
    sa = att[(att[:, 0] >= a) & (att[:, 0] <= b)]
    yaw_u = unwrap_deg(sa[:, 3])
    des_u = unwrap_deg(sa[:, 4])
    ekf_moved = yaw_u[-1] - yaw_u[0]
    des_moved = des_u[-1] - des_u[0]
    sr = rcin[(rcin[:, 0] >= a) & (rcin[:, 0] <= b)]
    stick = np.abs(sr[:, 1] - trim)
    print("alignment at %.2f s, window %.1f-%.1f s" % (ta, a, b))
    print("  rates: IMU %.0f Hz, ATT %.0f Hz, ANG %.0f Hz" % (rate_hz(imu, a, b), rate_hz(att, a, b), rate_hz(ang, a, b)))
    print("  yaw stick: max |C4-trim| %.0f us (deadzone %.0f), %.0f%% of samples outside it" %
          (stick.max(), dz, 100.0 * np.mean(stick > dz)))
    print("  EKF yaw moved      %+6.1f deg" % ekf_moved)
    print("  vehicle turned     %+6.1f deg (gyro, bias-corrected; largest excursion %+.1f)" %
          (turned, cum[np.argmax(np.abs(cum))]))
    print("  correction         %+6.1f deg (EKF yaw change less the turn)" % (ekf_moved - turned))
    print("  target moved       %+6.1f deg (ATT.DesYaw)" % des_moved)
    print("  gyro Z bias        %+.3f -> %+.3f deg/s" % (np.degrees(bz[0]), np.degrees(bz[-1])))
    # per-second trace
    for k in range(int(win)):
        lo, hi = a + k, a + k + 1
        i = (sa[:, 0] >= lo) & (sa[:, 0] < hi)
        if not np.any(i):
            continue
        j = (s[:, 0] >= lo) & (s[:, 0] < hi)
        print("    %5.1f s  yaw %+6.1f  des %+6.1f  turned %+6.1f" %
              (lo - ta, yaw_u[i][-1] - yaw_u[0], des_u[i][-1] - des_u[0], cum[j][-1] if np.any(j) else float('nan')))
