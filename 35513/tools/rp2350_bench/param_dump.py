#!/usr/bin/env python3
"""Dump every parameter, and the firmware version, to a file (bench backup).

Usage: param_dump.py OUTFILE   (run with ~/venv-ardupilot/bin/python, bridge on 5770)
"""
import sys
import time

from mav import connect, MAV

m = connect()
m.mav.autopilot_version_request_send(m.target_system, m.target_component)
m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_REQUEST_MESSAGE, 0,
                        MAV.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)
av = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=5)
m.mav.param_request_list_send(m.target_system, m.target_component)
params, total, t0 = {}, None, time.time()
indices = set()
while time.time() - t0 < 60:
    p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
    if p is None:
        if total is not None and len(params) >= total:
            break
        continue
    total = p.param_count
    params[p.param_id] = p.param_value
    indices.add(p.param_index)
    if len(params) >= total:
        break
# the serial link drops some; ask for the missing ones by index
for attempt in range(5):
    missing = [i for i in range(total) if i not in indices]
    if not missing:
        break
    for i in missing:
        m.mav.param_request_read_send(m.target_system, m.target_component, b"", i)
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
        if p is not None:
            params[p.param_id] = p.param_value
            indices.add(p.param_index)
with open(sys.argv[1], "w") as f:
    if av:
        f.write("# flight_sw_version 0x%08x git %s\n" % (av.flight_sw_version, bytes(av.flight_custom_version).hex()))
    for k in sorted(params):
        f.write("%s,%s\n" % (k, repr(params[k])))
print("%d of %s params" % (len(params), total))
