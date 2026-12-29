#!/usr/bin/env python3
"""Reboot an RPI_UAVFC N times and check, on each boot, that every UARTDriver port
has its thread and is transmitting.

usage: uart_boots.py N OUT.tsv HASH [mavlink|coldsim]    (bridge.py on tcp 5770)

Needs something to transmit on SERIAL1 and SERIAL2: OSD_TYPE2 5 with SERIAL1_PROTOCOL 42,
and GPS1_TYPE 1 with SERIAL2_PROTOCOL 5 (it probes with no GPS fitted). coldsim puts the
core voltage back to its power-on value over SWD and resets every power domain.
A boot passes with the right firmware, a new STAT_BOOTCNT, threads OTG1, UART0, UART1 and
UART_RX, TX bytes on OTG1, UART0 and UART1 over the interval between two reads, a GPS
detected and past "still configuring" (it has to ACK what we send), and no internal error.
"""
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "vtx_bench"))
import vtx  # noqa: E402
from pymavlink import mavutil  # noqa: E402
from pymavlink.mavftp import MAVFTP  # noqa: E402

MAV = mavutil.mavlink
WANT_THREADS = ("OTG1", "UART0", "UART1", "UART_RX")
WANT_TX = ("OTG1", "UART0", "UART1")
n, out, want_hash = int(sys.argv[1]), sys.argv[2], sys.argv[3]
how = sys.argv[4] if len(sys.argv) > 4 else "mavlink"
tmp = tempfile.mkdtemp()


def fetch(m, name):
    path = os.path.join(tmp, name)
    for _ in range(4):
        if os.path.exists(path):
            os.remove(path)
        ftp = MAVFTP(m, m.target_system, m.target_component)
        ftp.cmd_get(["@SYS/" + name, path])
        ftp.process_ftp_reply("OpenFileRO", timeout=4)
        if os.path.exists(path) and os.path.getsize(path):
            return open(path, errors="replace").read()
    return ""


def reboot(m):
    if how == "coldsim":
        m.close()
        r = subprocess.run([sys.executable, os.path.join(HERE, "..", "boot793", "swd793.py"), "coldsim"],
                           capture_output=True, text=True, timeout=120)
        if "watchdog reset" not in r.stdout:
            sys.exit("coldsim failed: " + r.stdout + r.stderr)
        return
    for _ in range(3):
        m.mav.command_long_send(m.target_system, m.target_component,
                                MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
        ack = m.recv_match(type="COMMAND_ACK", blocking=True, timeout=4)
        if ack is not None and ack.command == MAV.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN:
            m.close()
            return
    sys.exit("reboot not acknowledged")


def version(m):
    for _ in range(5):
        m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_REQUEST_MESSAGE, 0,
                                MAV.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)
        v = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=4)
        if v:
            return bytes(v.flight_custom_version).rstrip(b"\0").decode(errors="replace")
    return None


def bootcount(m):
    p = vtx.get_param(m, "STAT_BOOTCNT")
    return int(p.param_value) if p else -1


m = vtx.connect()
prev, npass = bootcount(m), 0
with open(out, "a") as fh:
    for k in range(n):
        reboot(m)
        t0 = time.time()
        time.sleep(2)
        m = vtx.connect()
        texts, t_end = [], time.time() + 8
        while time.time() < t_end:
            vtx.gcs_heartbeat(m)
            s = m.recv_match(type="STATUSTEXT", blocking=True, timeout=0.5)
            if s:
                texts.append(s.text)
        git, bc = version(m), bootcount(m)
        threads = {ln.split()[0] for ln in fetch(m, "threads.txt").split("\n") if ln.strip()}
        fetch(m, "uarts.txt")          # the counts are since the last read
        time.sleep(2)
        tx = {a: int(b) for a, b in re.findall(r"^SERIAL\d (\S+)\s+TX.=\s*(\d+)", fetch(m, "uarts.txt"), re.M)}
        bad = [t for t in WANT_THREADS if t not in threads]
        bad += [f"{u} silent" for u in WANT_TX if not tx.get(u)]
        bad += [t for t in texts if "internal error" in t.lower() or "watchdog" in t.lower()]
        m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_REQUEST_MESSAGE, 0,
                                MAV.MAVLINK_MSG_ID_GPS_RAW_INT, 0, 0, 0, 0, 0, 0)
        g = m.recv_match(type="GPS_RAW_INT", blocking=True, timeout=3)
        gps = f"GPS fix_type {g.fix_type if g else None}"
        if g is None or g.fix_type < MAV.GPS_FIX_TYPE_NO_FIX:
            bad.append("GPS not detected")
        # reported only while the GPS has not ACKed its configuration
        texts.clear()
        m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_RUN_PREARM_CHECKS,
                                0, 0, 0, 0, 0, 0, 0, 0)
        t_end = time.time() + 3
        while time.time() < t_end:
            s = m.recv_match(type="STATUSTEXT", blocking=True, timeout=0.5)
            if s:
                texts.append(s.text)
        bad += [t for t in texts if "configuring" in t or "waiting for GPS config" in t or "nternal error" in t]
        if not any("PreArm" in t for t in texts):
            bad.append("no pre-arm report")
        if not git or not want_hash.startswith(git):
            bad.append(f"git {git}")
        if bc != prev + 1:
            bad.append(f"bootcnt {prev}->{bc}")
        prev = bc
        npass += not bad
        line = f"{how}\t{git}\t{bc}\t{'PASS' if not bad else 'FAIL ' + '; '.join(bad)}\t" + \
               " ".join(f"{a}={b}" for a, b in sorted(tx.items())) + f"\t{gps}\t{time.time() - t0:.0f}s"
        fh.write(line + "\n")
        fh.flush()
        print(line, flush=True)
print(f"{npass} of {n} boots passed")
