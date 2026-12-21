#!/usr/bin/env python3
"""Set one parameter N times, alternating values, to fill parameter storage
sectors and force sector switches and erases, while timing the board's
RAW_IMU stream (board clock) for stalls. Usage: MAV_PORT=n storage_burst.py NAME N BASE"""
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtx_bench"))
import vtx  # noqa: E402
from pymavlink import mavutil  # noqa: E402
MAV = mavutil.mavlink
name, n, base = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
m = vtx.connect()
m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                        MAV.MAVLINK_MSG_ID_RAW_IMU, 20000, 0, 0, 0, 0, 0)
last_us, gaps, txt, acks, miss, lat = None, [], [], 0, 0, []
t0 = time.time()
for i in range(n):
    val = base + (i % 50)
    m.mav.param_set_send(m.target_system, m.target_component, name.encode(), val, MAV.MAV_PARAM_TYPE_REAL32)
    t_send = time.time()
    deadline = t_send + 2.0
    got = False
    while time.time() < deadline:
        msg = m.recv_match(blocking=True, timeout=0.2)
        if msg is None:
            continue
        t = msg.get_type()
        if t == "RAW_IMU":
            if last_us is not None and msg.time_usec > last_us:
                gaps.append(((msg.time_usec - last_us) / 1000.0, i))
            last_us = msg.time_usec
        elif t == "STATUSTEXT":
            txt.append((i, msg.text))
        elif t == "PARAM_VALUE" and msg.param_id == name and abs(msg.param_value - val) < 1e-3:
            acks += 1
            lat.append(((time.time() - t_send) * 1000.0, i))
            got = True
            break
    if not got:
        miss += 1
    if i % 50 == 0:
        vtx.gcs_heartbeat(m)
final = base + ((n - 1) % 50)
gaps.sort(reverse=True)
print(f"{n} sets in {time.time() - t0:.1f} s, {acks} acked, {miss} not acked; final value {final}")
print("largest RAW_IMU gaps (ms, at set #):", [(round(g, 1), i) for g, i in gaps[:12]])
print("gaps over 100 ms:", sum(1 for g, _ in gaps if g > 100), "over 30 ms:", sum(1 for g, _ in gaps if g > 30), "of", len(gaps))
lat_s = sorted(x for x, _ in lat)
print("ack latency ms: median %.1f, p99 %.1f, max %.1f" % (lat_s[len(lat_s) // 2], lat_s[int(len(lat_s) * 0.99)], lat_s[-1]))
print("slowest acks (ms, at set #):", [(round(x, 1), i) for x, i in sorted(lat, reverse=True)[:12]])
print("acks over 100 ms:", sum(1 for x in lat_s if x > 100), "over 50 ms:", sum(1 for x in lat_s if x > 50))
for i, x in txt:
    print("TEXT at #%d: %s" % (i, x))
