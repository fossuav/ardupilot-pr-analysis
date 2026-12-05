"""The card's log list (LOG_ENTRY: number, size, last-write UTC) from a tlog. usage: python3 ft_logentry.py TLOG"""
import datetime
import sys
from pymavlink import mavutil
t = mavutil.mavlink_connection(sys.argv[1])
seen = set()
while True:
    x = t.recv_match(type=['LOG_ENTRY'])
    if x is None:
        break
    if x.id in seen:
        continue
    seen.add(x.id)
    ts = datetime.datetime.fromtimestamp(x.time_utc, datetime.timezone.utc).isoformat() if x.time_utc else '-'
    print(f'log {x.id:3d} of {x.num_logs} last {x.last_log_num}  size {x.size:9d}  utc {ts}')
