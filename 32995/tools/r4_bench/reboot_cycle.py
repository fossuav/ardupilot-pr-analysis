#!/usr/bin/env python3
"""Soft-reboot the board N times over MAVLink; after each boot record the time
to the first heartbeat, STAT_BOOTCNT, a parameter's value and the boot
messages. Usage: MAV_PORT=n reboot_cycle.py N PARAM"""
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtx_bench"))
import vtx  # noqa: E402
from pymavlink import mavutil  # noqa: E402
MAV = mavutil.mavlink
n, pname = int(sys.argv[1]), sys.argv[2]
m = vtx.connect()
for k in range(n):
    for _ in range(3):
        m.mav.command_long_send(m.target_system, m.target_component,
                                MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
        ack = m.recv_match(type="COMMAND_ACK", blocking=True, timeout=2)
        if ack is not None and ack.command == MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN:
            break
    else:
        sys.exit("reboot %d not acknowledged" % k)
    t0 = time.time()
    m.close()
    time.sleep(1.0)
    m = vtx.connect()
    t_hb = time.time() - t0
    txt = []
    t_ready = None
    while time.time() - t0 < 40:
        vtx.gcs_heartbeat(m)
        msg = m.recv_match(type=["STATUSTEXT", "HEARTBEAT"], blocking=True, timeout=0.5)
        if msg is not None and msg.get_type() == "STATUSTEXT":
            txt.append(msg.text)
            if "ArduPilot Ready" in msg.text:
                t_ready = time.time() - t0
                t_end = time.time() + 2
                while time.time() < t_end:
                    msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=0.5)
                    if msg is not None:
                        txt.append(msg.text)
                break
    bc = vtx.get_param(m, "STAT_BOOTCNT")
    pv = vtx.get_param(m, pname)
    print("boot %d: Ready %s s after the ack, STAT_BOOTCNT %s, %s %s" % (
        k + 1, "%.1f" % t_ready if t_ready else "never", bc.param_value if bc else None, pname, "%.9g" % pv.param_value if pv else None), flush=True)
    other = [x for x in txt if x not in ("Calibrating barometer", "Initialising ArduPilot",
                                         "Barometer 1 calibration complete", "ArduPilot Ready", "RCOut: PWM:1-8")]
    if other or not t_ready:
        print("    texts:", txt, flush=True)
