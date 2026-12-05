"""Wall-clock span of a DataFlash log (from GPS week/ms) and of a tlog (from SYSTEM_TIME),
so the two can be lined up. usage: python3 ft_clock.py LOG.bin TLOG"""
import datetime
import sys

from pymavlink import mavutil

GPS_EPOCH = datetime.datetime(1980, 1, 6, tzinfo=datetime.timezone.utc)
LEAP = 18


def gps_utc(wk, ms):
    return GPS_EPOCH + datetime.timedelta(weeks=wk, milliseconds=ms) - datetime.timedelta(seconds=LEAP)


m = mavutil.mavlink_connection(sys.argv[1])
first = last = None
while True:
    x = m.recv_match(type='GPS')
    if x is None:
        break
    if x.GWk == 0:
        continue
    t = gps_utc(x.GWk, x.GMS)
    first = first or (t, x.TimeUS)
    last = (t, x.TimeUS)
print('BIN GPS first', first[0].isoformat(), 'TimeUS', first[1], ' last', last[0].isoformat(), 'TimeUS', last[1])

t = mavutil.mavlink_connection(sys.argv[2])
rows = []
while True:
    x = t.recv_match(type=['SYSTEM_TIME', 'HEARTBEAT', 'STATUSTEXT'])
    if x is None:
        break
    if x.get_srcSystem() != 1:
        continue
    if x.get_type() == 'SYSTEM_TIME':
        rows.append((x._timestamp, x.time_unix_usec, x.time_boot_ms))
utc = lambda us: datetime.datetime.fromtimestamp(us / 1e6, datetime.timezone.utc).isoformat()
print('TLOG SYSTEM_TIME n', len(rows))
for r in rows[:3] + rows[-3:]:
    print('  pc', utc(r[0] * 1e6), ' vehicle', utc(r[1]) if r[1] else 0, ' boot_ms', r[2])
