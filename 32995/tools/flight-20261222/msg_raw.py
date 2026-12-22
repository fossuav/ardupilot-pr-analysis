#!/usr/bin/env python3
"""Print MSG text with raw TimeUS seconds, for lining statustexts up with other tools.

usage: msg_raw.py LOG [SUBSTRING ...]
"""
import sys
from pymavlink import mavutil

m = mavutil.mavlink_connection(sys.argv[1])
subs = sys.argv[2:]
while True:
    r = m.recv_match(type='MSG')
    if r is None:
        break
    if not subs or any(s in r.Message for s in subs):
        print(f'{r.TimeUS * 1e-6:9.3f} {r.Message}')
