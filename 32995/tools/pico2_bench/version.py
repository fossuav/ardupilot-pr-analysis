#!/usr/bin/env python3
"""Print the board's version and uptime on the bench bridge."""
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
m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_REQUEST_MESSAGE, 0,
                        MAV.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)
av = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=5)
if av:
    print("git", bytes(av.flight_custom_version).rstrip(b"\0").decode(errors="replace"))
st = m.recv_match(type="SYSTEM_TIME", blocking=True, timeout=5)
if st:
    print("uptime s", st.time_boot_ms / 1000.0)
ss = m.recv_match(type="SYS_STATUS", blocking=True, timeout=5)
if ss:
    print("load %", ss.load / 10.0)
