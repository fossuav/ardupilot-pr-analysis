#!/usr/bin/env python3
"""As prearm.py, but waits up to 120 s for the board to appear (a bridge opened late)."""
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
t0 = time.time()
while time.time() - t0 < 120:
    hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
    if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
        m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
        break
m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_RUN_PREARM_CHECKS,
                        0, 0, 0, 0, 0, 0, 0, 0)
texts = []
t0 = time.time()
while time.time() - t0 < 5:
    msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
    if msg is not None and msg.text not in texts:
        texts.append(msg.text)
for t in texts:
    print(t)
