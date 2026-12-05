"""Script files logged in a BIN, and the attitude estimates in a tlog over time (ATTITUDE = primary AHRS,
AHRS2 = secondary, SCALED_IMU accel). usage: python3 ft_tlogatt.py LOG.bin TLOG"""
import math
import sys
from pymavlink import mavutil
names = {}
b = mavutil.mavlink_connection(sys.argv[1])
while True:
    x = b.recv_match(type='FILE')
    if x is None:
        break
    names[x.FileName] = max(names.get(x.FileName, 0), x.Offset + x.Length)
print('FILE contents logged:', names)
t = mavutil.mavlink_connection(sys.argv[2])
last = {}
t0 = None
nxt = 0
while True:
    x = t.recv_match(type=['ATTITUDE', 'AHRS2', 'SCALED_IMU', 'RAW_IMU', 'EKF_STATUS_REPORT'])
    if x is None:
        break
    if x.get_srcSystem() != 1:
        continue
    t0 = t0 or x._timestamp
    last[x.get_type()] = x
    tt = x._timestamp - t0
    if tt >= nxt and 'ATTITUDE' in last:
        a = last['ATTITUDE']
        s = f'{tt:6.0f} s  primary roll {math.degrees(a.roll):6.1f} pitch {math.degrees(a.pitch):6.1f}'
        if 'AHRS2' in last:
            h = last['AHRS2']
            s += f'  AHRS2 roll {math.degrees(h.roll):6.1f} pitch {math.degrees(h.pitch):6.1f}'
        i = last.get('SCALED_IMU') or last.get('RAW_IMU')
        if i is not None:
            ax, ay, az = i.xacc, i.yacc, i.zacc
            s += f'  accel-only roll {math.degrees(math.atan2(-ay, -az)):6.1f} pitch {math.degrees(math.atan2(ax, math.hypot(ay, az))):6.1f}'
        if 'EKF_STATUS_REPORT' in last:
            s += f'  ekf flags {last["EKF_STATUS_REPORT"].flags}'
        print(s)
        nxt += 30
