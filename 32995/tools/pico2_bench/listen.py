#!/usr/bin/env python3
"""Collect STATUSTEXT from the board on the bench bridge for SECONDS, sending a GCS
heartbeat, then run the pre-arm checks. Usage: listen.py SECONDS [PREFIX]"""
import sys
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
secs = float(sys.argv[1])
prefix = sys.argv[2] if len(sys.argv) > 2 else ""
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
t0 = time.time()
while time.time() - t0 < 120:
    hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
    if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
        m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
        break
seen = []
t0 = time.time()
last_hb = 0
while time.time() - t0 < secs:
    if time.time() - last_hb > 1:
        m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
        last_hb = time.time()
    msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
    if msg is not None and msg.text.startswith(prefix) and msg.text not in seen:
        seen.append(msg.text)
m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_RUN_PREARM_CHECKS, 0, 0, 0, 0, 0, 0, 0, 0)
t0 = time.time()
while time.time() - t0 < 4:
    msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
    if msg is not None and "PreArm" in msg.text and msg.text not in seen:
        seen.append(msg.text)
for t in seen:
    print(t)
