#!/usr/bin/env python3
"""SmartAudio bench helper over the COM15 bridge (tcpin:5770).

  MAV_PORT=5791 vtx.py ... selects the bridge port (default 5770).

  vtx.py get REGEX                      print matching parameters
  vtx.py set NAME=VAL [NAME=VAL...] [--watch S]   set, read back, then watch STATUSTEXT
  vtx.py reboot [--watch S]             reboot and watch STATUSTEXT from the new boot
  vtx.py watch S                        watch STATUSTEXT
Every STATUSTEXT is printed with seconds since the command started.
"""
import os
import re
import sys
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
T0 = time.time()


def log(msg):
    print(f"{time.time() - T0:6.1f} {msg}", flush=True)


def connect():
    m = mavutil.mavlink_connection("tcpin:0.0.0.0:%s" % os.environ.get("MAV_PORT", "5770"),
                                    source_system=255, source_component=190)
    end = time.time() + 40
    while time.time() < end:
        hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
            m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
            gcs_heartbeat(m)
            return m
    sys.exit("no heartbeat")


def get_param(m, name, tries=5):
    for _ in range(tries):
        m.mav.param_request_read_send(m.target_system, m.target_component, name.encode(), -1)
        end = time.time() + 2
        while time.time() < end:
            p = m.recv_match(type=["PARAM_VALUE", "STATUSTEXT"], blocking=True, timeout=0.5)
            if p is None:
                continue
            if p.get_type() == "STATUSTEXT":
                log(f"text: {p.text}")
                continue
            if p.param_id == name:
                return p
    return None


def all_params(m):
    m.mav.param_request_list_send(m.target_system, m.target_component)
    got, total, last = {}, None, time.time()
    while time.time() - last < 3:
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.5)
        if p is None:
            continue
        last = time.time()
        got[p.param_id] = p.param_value
        total = p.param_count
        if total and len(got) >= total:
            break
    return got


def gcs_heartbeat(m):
    # the autopilot sends STATUSTEXT only on links it has heard from
    m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)


def watch(m, secs, pattern=None):
    end = time.time() + secs
    last_hb = 0
    while time.time() < end:
        if time.time() - last_hb > 1:
            gcs_heartbeat(m)
            last_hb = time.time()
        msg = m.recv_match(type=["STATUSTEXT", "SYS_STATUS"], blocking=True, timeout=0.5)
        if msg is None:
            continue
        if msg.get_type() == "SYS_STATUS":
            continue
        log(f"text: {msg.text}")


def batt(m):
    s = m.recv_match(type="SYS_STATUS", blocking=True, timeout=5)
    if s:
        log(f"battery {s.voltage_battery / 1000.0:.2f} V")


def main():
    op = sys.argv[1]
    args = sys.argv[2:]
    secs = 0
    if "--watch" in args:
        i = args.index("--watch")
        secs = float(args[i + 1])
        del args[i:i + 2]
    m = connect()
    log("connected")
    if op == "get":
        rx = re.compile(args[0])
        for k, v in sorted(all_params(m).items()):
            if rx.search(k):
                # 9 significant digits: a float32 read back exactly
                print(f"{k} {v:.9g}")
    elif op == "set":
        for a in args:
            name, val = a.split("=")
            cur = get_param(m, name)
            if cur is None:
                sys.exit(f"{name}: no such parameter")
            m.mav.param_set_send(m.target_system, m.target_component, name.encode(), float(val), cur.param_type)
            time.sleep(0.3)
            back = get_param(m, name)
            log(f"{name} {cur.param_value:g} -> {back.param_value:g}")
        watch(m, secs)
    elif op == "reboot":
        batt(m)
        for _ in range(3):
            m.mav.command_long_send(m.target_system, m.target_component,
                                    MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
            ack = m.recv_match(type="COMMAND_ACK", blocking=True, timeout=2)
            if ack is not None and ack.command == MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN:
                break
        else:
            sys.exit("reboot not acknowledged")
        log(f"reboot acknowledged ({ack.result})")
        m.close()
        time.sleep(2)
        m = connect()
        log("reconnected")
        watch(m, secs)
        batt(m)
    elif op == "watch":
        watch(m, float(args[0]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
