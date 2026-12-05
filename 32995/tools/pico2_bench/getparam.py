#!/usr/bin/env python3
"""Read named parameters over the bench bridge. Usage: getparam.py NAME..."""
import sys
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
t0 = time.time()
while time.time() - t0 < 30:
    hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
    if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
        m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
        break
for name in sys.argv[1:]:
    for _ in range(3):
        m.mav.param_request_read_send(m.target_system, m.target_component, name.encode(), -1)
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        if p and p.param_id == name:
            print(name, f"{p.param_value:.9g}")
            break
    else:
        print(name, "no reply")
