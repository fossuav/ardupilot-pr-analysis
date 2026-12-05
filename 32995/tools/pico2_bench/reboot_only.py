#!/usr/bin/env python3
"""Send one reboot command to the board on the bench bridge and exit."""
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
m.mav.command_long_send(m.target_system, m.target_component,
                        MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
ack = m.recv_match(type="COMMAND_ACK", blocking=True, timeout=3)
print("reboot ack", ack.result if ack else None)
