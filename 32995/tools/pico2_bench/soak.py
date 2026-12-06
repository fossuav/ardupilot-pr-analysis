#!/usr/bin/env python3
"""Closed-port reboot soak on the bench Pico 2 (COM16).

Each cycle: open the bridge, wait for a heartbeat, run the pre-arm checks
(internal error 0x8000 is the USB boot stall), read STAT_BOOTCNT, send a reboot,
close the bridge at once, keep the port closed for CLOSED seconds through the
boot. A cycle with no heartbeat checks whether COM16 still exists; if it has
gone, the soak stops and leaves the board as it is for SWD.

Usage: soak.py CYCLES [CLOSED_S] [LOGFILE]
Run with no bridge or OpenOCD running.
"""
import os
import subprocess
import sys
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
BRIDGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripting_profile", "bridge.py")
cycles = int(sys.argv[1])
closed_s = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
logf = open(sys.argv[3] if len(sys.argv) > 3 else "soak.log", "a")


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    logf.write(line + "\n")
    logf.flush()


def winpath(p):
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()


def start_bridge():
    return subprocess.Popen(["python.exe", winpath(BRIDGE), "COM16", "127.0.0.1", "5770"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_bridge(p):
    p.terminate()
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        p.kill()


def com16_present():
    out = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                          "Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -match 'COM16' } | "
                          "Select-Object -ExpandProperty FriendlyName"], capture_output=True, text=True).stdout
    return "COM16" in out


def wait_hb(m, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
            m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
            return True
    return False


def prearm(m):
    m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
    m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_RUN_PREARM_CHECKS, 0, 0, 0, 0, 0, 0, 0, 0)
    texts = []
    t0 = time.time()
    while time.time() - t0 < 5:
        msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
        if msg is not None and msg.text not in texts:
            texts.append(msg.text)
    return texts


def bootcnt(m):
    for _ in range(3):
        m.mav.param_request_read_send(m.target_system, m.target_component, b"STAT_BOOTCNT", -1)
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        if p and p.param_id == "STAT_BOOTCNT":
            return int(p.param_value)
    return None


stall_boots = 0
good_boots = 0
for cyc in range(1, cycles + 1):
    br = start_bridge()
    m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
    if not wait_hb(m, 45):
        m.close()
        stop_bridge(br)
        present = com16_present()
        log(f"cycle {cyc}: NO HEARTBEAT in 45 s; COM16 {'present' if present else 'GONE'}")
        if not present:
            log(f"VANISHED after {good_boots} good boots; leaving the board for SWD")
            sys.exit(2)
        continue
    texts = prearm(m)
    ie = any("Internal errors" in t for t in texts)
    n = bootcnt(m)
    pre = [t for t in texts if t.startswith("PreArm")]
    if ie:
        stall_boots += 1
    good_boots += 1
    log(f"cycle {cyc}: boot {n}, 0x8000 {'YES' if ie else 'no'}, {len(pre)} PreArm lines; "
        f"so far {stall_boots} latched in {good_boots}")
    if cyc == cycles:
        m.close()
        stop_bridge(br)
        break
    m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
    m.recv_match(type="COMMAND_ACK", blocking=True, timeout=3)
    stop_bridge(br)
    m.close()
    time.sleep(closed_s)
log(f"done: {good_boots} boots came back, {stall_boots} latched 0x8000")
