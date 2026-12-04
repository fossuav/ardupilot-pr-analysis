#!/usr/bin/env python3
"""Time image builds of a program: change it, restart scripting, read the
bench-only "Lua: image build N ms" line. Needs the timing build.

Usage: build_time.py PROGRAM N HEAP_KB
"""
import re
import sys
import time

from mav import connect, command, ftp, param_set, MAV

program, n, heap_kb = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
src = open(program).read()
m = connect()
param_set(m, "SCR_HEAP_SIZE", heap_kb * 1024)
times = []
for i in range(n):
    path = "/tmp/claude-1000/s/512742464708/scratchpad/bt_prog.lua"
    open(path, "w").write(src + "-- time %d %f\n" % (i, time.time()))
    ftp(m, "put", path, "/APM/scripts/large_program.lua")
    command(m, MAV.MAV_CMD_SCRIPTING, MAV.SCRIPTING_CMD_STOP_AND_RESTART)
    t0, ms, loaded = time.time(), None, False
    while time.time() - t0 < 60 and not (ms is not None and loaded):
        msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
        if msg is None:
            continue
        mm = re.search(r"image build (\d+) ms", msg.text)
        if mm and "gc" in msg.text:
            print("   ", msg.text, flush=True)
        if mm:
            ms = int(mm.group(1))
        if "LARGE_PROGRAM: loaded" in msg.text:
            loaded = True
        if "Insufficent memory" in msg.text or "short of memory" in msg.text:
            break
    print("build %d: %s ms, %s" % (i, ms, "loaded" if loaded else "NOT loaded"), flush=True)
    if ms is not None:
        times.append(ms)
if times:
    times.sort()
    print("%d builds: min %d median %d max %d ms" % (len(times), times[0], times[len(times) // 2], times[-1]))
