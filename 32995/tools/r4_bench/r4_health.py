#!/usr/bin/env python3
"""Snapshot an RP2350 board's health over the bench bridge: sensors, load,
memory, then the @SYS text files. Usage: MAV_PORT=n r4_health.py SECS OUTDIR"""
import math
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtx_bench"))
import vtx  # noqa: E402
from pymavlink import mavutil  # noqa: E402
from pymavlink.mavftp import MAVFTP  # noqa: E402
MAV = mavutil.mavlink
secs, out = float(sys.argv[1]), sys.argv[2]
os.makedirs(out, exist_ok=True)
m = vtx.connect()
for mid, hz in ((MAV.MAVLINK_MSG_ID_SYS_STATUS, 2), (MAV.MAVLINK_MSG_ID_RAW_IMU, 10),
                (MAV.MAVLINK_MSG_ID_SCALED_PRESSURE, 5), (MAV.MAVLINK_MSG_ID_MEMINFO, 1),
                (MAV.MAVLINK_MSG_ID_POWER_STATUS, 1), (MAV.MAVLINK_MSG_ID_ATTITUDE, 50)):
    m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                            mid, 1e6 / hz, 0, 0, 0, 0, 0)
acc, gyr, prs, tmp, load, mem, vcc, att_t, txt = [], [], [], [], [], [], [], [], []
health = None
t0 = time.time()
while time.time() - t0 < secs:
    vtx.gcs_heartbeat(m)
    msg = m.recv_match(blocking=True, timeout=0.5)
    if msg is None:
        continue
    t = msg.get_type()
    if t == "RAW_IMU":
        acc.append((msg.xacc, msg.yacc, msg.zacc)); gyr.append((msg.xgyro, msg.ygyro, msg.zgyro))
    elif t == "SCALED_PRESSURE":
        prs.append(msg.press_abs); tmp.append(msg.temperature / 100.0)
    elif t == "SYS_STATUS":
        load.append(msg.load / 10.0)
        health = (msg.onboard_control_sensors_present, msg.onboard_control_sensors_enabled,
                  msg.onboard_control_sensors_health)
    elif t == "MEMINFO":
        mem.append(msg.freemem32 if getattr(msg, "freemem32", 0) else msg.freemem)
    elif t == "POWER_STATUS":
        vcc.append(msg.Vcc / 1000.0)
    elif t == "ATTITUDE":
        att_t.append(msg.time_boot_ms)
    elif t == "STATUSTEXT":
        txt.append(msg.text)


def st(v):
    return "n=%d mean %.3f min %.3f max %.3f sd %.3f" % (len(v), sum(v) / len(v), min(v), max(v),
                                                       (sum((x - sum(v) / len(v)) ** 2 for x in v) / len(v)) ** 0.5) if v else "none"


print("accel |a| (mg)", st([math.sqrt(a * a + b * b + c * c) for a, b, c in acc]))
for i, ax in enumerate("xyz"):
    print("accel %s (mg)" % ax, st([a[i] for a in acc]))
for i, ax in enumerate("xyz"):
    print("gyro %s (mrad/s)" % ax, st([g[i] for g in gyr]))
print("baro hPa", st(prs)); print("baro temp C", st(tmp)); print("load %", st(load))
print("free mem", st(mem)); print("Vcc", st(vcc))
if len(att_t) > 1:
    d = [b - a for a, b in zip(att_t, att_t[1:])]
    print("ATTITUDE gaps ms: n=%d max %d, >100ms %d" % (len(d), max(d), sum(1 for x in d if x > 100)))
if health:
    p, e, h = health
    print("sensors present 0x%08x enabled 0x%08x health 0x%08x unhealthy-enabled 0x%08x" % (p, e, h, e & ~h))
for x in txt:
    print("TEXT:", x)
ftp = MAVFTP(m, m.target_system, m.target_component)
for f in ("tasks.txt", "threads.txt", "timers.txt", "uarts.txt", "dma.txt", "memory.txt", "storage.bin"):
    ftp.cmd_get(["@SYS/" + f, os.path.join(out, f)])
    r = ftp.process_ftp_reply("OpenFileRO", timeout=30)
    print("got @SYS/%s err %s size %s" % (f, r.error_code, os.path.getsize(os.path.join(out, f)) if os.path.exists(os.path.join(out, f)) else None))
