#!/usr/bin/env python3
"""Upload a benchmark script, restart scripting and print STATUSTEXT until
the benchmark reports done or fails to load (or SECS pass).

Usage: try_bench.py LOCAL_LUA [SECS] [REMOTE]
"""
import sys
import time

from mav import connect, command, ftp, MAV

local = sys.argv[1]
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 90
remote = sys.argv[3] if len(sys.argv) > 3 else "/APM/scripts/bench_vm.lua"
m = connect()
ok, _ = ftp(m, "put", local, remote)
print("put", "ok" if ok else "FAILED")
command(m, MAV.MAV_CMD_SCRIPTING, MAV.SCRIPTING_CMD_STOP_AND_RESTART)
t0 = time.time()
fails = 0
while time.time() - t0 < secs:
    msg = m.recv_match(type=["STATUSTEXT"], blocking=True, timeout=1)
    if msg is None or msg.text.startswith(("EKF3", "PreArm")):
        continue
    print(f"{time.time() - t0:6.1f} {msg.text}", flush=True)
    if "BV: done" in msg.text:
        break
    if "Insufficent memory" in msg.text or "error" in msg.text.lower():
        fails += 1
        if fails >= 2:
            break
