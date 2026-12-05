"""Per log: pitch at each launch trigger message, peak baro height and GPS speed, peak acceleration,
and the attitude and speed at disarm. usage: python3 ft_launchsumm.py LOG.bin"""
import sys
import numpy as np
from pymavlink import DFReader
log = DFReader.DFReader_binary(sys.argv[1], zero_time_base=False)
t0 = None
att, baro, gps, imu, msgs, rcou = [], [], [], [], [], []
while True:
    m = log.recv_match(type=['ATT', 'BARO', 'GPS', 'IMU', 'MSG', 'RCOU'])
    if m is None:
        break
    if t0 is None:
        t0 = m.TimeUS
    t = (m.TimeUS - t0) * 1e-6
    k = m.get_type()
    if k == 'ATT':
        att.append((t, m.Roll, m.Pitch))
    elif k == 'BARO' and m.I == 0:
        baro.append((t, m.Alt))
    elif k == 'GPS' and m.I == 0:
        gps.append((t, m.Spd))
    elif k == 'IMU' and m.I == 0:
        imu.append((t, np.sqrt(m.AccX ** 2 + m.AccY ** 2 + m.AccZ ** 2)))
    elif k == 'MSG':
        msgs.append((t, m.Message))
    elif k == 'RCOU':
        rcou.append((t, m.C1))
att, baro, gps, imu, rcou = map(np.array, (att, baro, gps, imu, rcou))
pitch_at = lambda t: np.interp(t, att[:, 0], att[:, 2])
for t, s in msgs:
    if 'Armed AUTO' in s or 'Triggered' in s or 'disarmed' in s or 'Throttle armed' in s:
        print(f'  {t:7.2f} {s:45s} pitch {pitch_at(t):6.1f} roll {np.interp(t, att[:, 0], att[:, 1]):6.1f}')
print(f'  baro max {baro[:, 1].max():.1f} m at {baro[baro[:, 1].argmax(), 0]:.1f} s; GPS speed max {gps[:, 1].max():.1f} m/s at {gps[gps[:, 1].argmax(), 0]:.1f} s; '
      f'|acc| max {imu[:, 1].max():.0f} m/s/s at {imu[imu[:, 1].argmax(), 0]:.2f} s; motor max {rcou[:, 1].max():.0f}')
