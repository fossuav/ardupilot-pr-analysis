#!/usr/bin/env python3
"""Time a full parameter download over the bench bridge."""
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
params, total = {}, None
t0 = time.time()
m.mav.param_request_list_send(m.target_system, m.target_component)
last = time.time()
while time.time() - last < 3:
    p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
    if p is None:
        continue
    params[p.param_index] = p.param_value
    total = p.param_count
    last = time.time()
    if total and len(params) >= total:
        break
print(f"params {len(params)} of {total} in {last - t0:.2f} s")
