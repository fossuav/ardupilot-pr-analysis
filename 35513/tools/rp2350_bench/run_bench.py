#!/usr/bin/env python3
"""Restart scripting N times and record the benchmark's results each time.

Usage: run_bench.py OUTFILE N [LABEL]   (bench_vm.lua already on the board)
Every STATUSTEXT from scripting start to 'BV: done' goes into OUTFILE, so
image builds and 'running from' messages are kept with the figures.
"""
import sys
import time

from mav import connect, command, MAV

out, n = sys.argv[1], int(sys.argv[2])
label = sys.argv[3] if len(sys.argv) > 3 else ""
m = connect()
with open(out, "a") as f:
    f.write("## %s %s\n" % (label, time.strftime("%Y-%m-%d %H:%M:%S")))
    for i in range(n):
        command(m, MAV.MAV_CMD_SCRIPTING, MAV.SCRIPTING_CMD_STOP_AND_RESTART)
        t0 = time.time()
        done = False
        while time.time() - t0 < 120 and not done:
            msg = m.recv_match(type=["STATUSTEXT"], blocking=True, timeout=1)
            if msg is None or msg.text.startswith(("EKF3", "PreArm")):
                continue
            line = "%d %6.1f %s" % (i, time.time() - t0, msg.text)
            print(line, flush=True)
            f.write(line + "\n")
            done = "BV: done" in msg.text or "Insufficent memory" in msg.text
        f.flush()
