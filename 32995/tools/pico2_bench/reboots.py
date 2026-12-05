#!/usr/bin/env python3
"""Reboot the board on the bench bridge N times; after each boot report version,
uptime at first heartbeat, and the pre-arm result (MAV_CMD_RUN_PREARM_CHECKS).

Usage: reboots.py N
"""
import sys
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
N = int(sys.argv[1])
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)


def wait_hb(timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
            m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
            return hb
    return None


def prearm_report(settle):
    """Wait settle s after boot, then run the pre-arm checks and collect text."""
    texts = []
    t0 = time.time()
    while time.time() - t0 < settle:
        msg = m.recv_match(type=["STATUSTEXT", "HEARTBEAT"], blocking=True, timeout=1)
        if msg is not None and msg.get_type() == "STATUSTEXT":
            texts.append(msg.text)
        if msg is not None and msg.get_type() == "HEARTBEAT":
            m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
    m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_RUN_PREARM_CHECKS,
                            0, 0, 0, 0, 0, 0, 0, 0)
    t0 = time.time()
    while time.time() - t0 < 4:
        msg = m.recv_match(type=["STATUSTEXT", "HEARTBEAT", "SYS_STATUS"], blocking=True, timeout=1)
        if msg is not None and msg.get_type() == "STATUSTEXT":
            texts.append(msg.text)
        if msg is not None and msg.get_type() == "HEARTBEAT":
            m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
    return texts


def uptime_s():
    m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_REQUEST_MESSAGE, 0,
                            MAV.MAVLINK_MSG_ID_SYSTEM_TIME, 0, 0, 0, 0, 0, 0)
    st = m.recv_match(type="SYSTEM_TIME", blocking=True, timeout=3)
    return st.time_boot_ms / 1000.0 if st else None


if not wait_hb(30):
    sys.exit("no heartbeat")
for i in range(N):
    m.mav.command_long_send(m.target_system, m.target_component,
                            MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
    time.sleep(3)
    # drain anything from before the reboot
    while m.recv_match(blocking=False):
        pass
    hb = wait_hb(60)
    if not hb:
        print(f"boot {i + 1}: NO HEARTBEAT within 60 s")
        break
    up = uptime_s()
    texts = prearm_report(12)
    keep = [t for t in texts if "PreArm" in t or "rror" in t or "ArduCopter" in t or "atchdog" in t]
    seen = []
    for t in keep:
        if t not in seen:
            seen.append(t)
    ie = any("Internal errors" in t for t in texts)
    print(f"boot {i + 1}: heartbeat at uptime {up} s; internal error {'YES' if ie else 'no'}")
    for t in seen:
        print("   ", t)
