#!/usr/bin/env python3
"""Smallest SCR_HEAP_SIZE a large Lua program loads in, on the bench board,
after LuaHeapNeeded in the PR's autotest but with scripting restarts.

Usage: heap_needed.py PROGRAM LOW_KB HIGH_KB [rebuild]
With 'rebuild' the program is changed before every try, so an images-on
build compiles its image again each time: the heap a build needs. Without
it the first try builds the image and the rest run from it. SCR_DEBUG_OPTS
66 (2 memory after each run, 64 no heap expansion) is left set; restore it.
"""
import re
import sys
import time

from mav import connect, command, ftp, param_set, MAV

program, low, high = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rebuild = len(sys.argv) > 4 and sys.argv[4] == "rebuild"
REMOTE = "/APM/scripts/large_program.lua"
OUTCOME = re.compile(r"LARGE_PROGRAM: loaded|Insufficent memory|not enough mem|error loading"
                     r"|allocate a lua state|Unable to allocate|no memory to build")
MEM = re.compile(r"Lua: Time: (\d+) Mem: (\d+) \+ (-?\d+)")
src = open(program).read()
m = connect()
param_set(m, "SCR_DEBUG_OPTS", 66)
tries = 0
if not rebuild:
    open("/tmp/claude-1000/s/512742464708/scratchpad/hn_prog.lua", "w").write(src)
    ftp(m, "put", "/tmp/claude-1000/s/512742464708/scratchpad/hn_prog.lua", REMOTE)


def held_with(kb):
    global tries
    tries += 1
    if rebuild:
        path = "/tmp/claude-1000/s/512742464708/scratchpad/hn_prog.lua"
        open(path, "w").write(src + "-- try %d %f\n" % (tries, time.time()))
        ftp(m, "put", path, REMOTE)
    param_set(m, "SCR_HEAP_SIZE", kb * 1024)
    command(m, MAV.MAV_CMD_SCRIPTING, MAV.SCRIPTING_CMD_STOP_AND_RESTART)
    t0 = time.time()
    loaded, mems, notes, buf = None, [], [], ""
    while time.time() - t0 < 60:
        msg = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
        if msg is None:
            continue
        # long messages arrive in two parts
        text = buf + msg.text if buf else msg.text
        buf = ""
        if text.startswith("Lua: image") or text.startswith("Lua: no memory") or "short of memory" in text:
            notes.append("%.1fs %s" % (time.time() - t0, text))
        if OUTCOME.search(text):
            if loaded is None:
                loaded = "LARGE_PROGRAM: loaded" in text
                if not loaded:
                    notes.append(text)
                    break
        mm = MEM.search(text)
        if mm and loaded:
            mems.append(int(mm.group(2)))
            if len(mems) >= 2:
                break
    held = mems[-1] if mems else None
    print("%4d KB: %s%s  [%s]" % (kb, "loads, holds %s bytes" % held if loaded else "does not load",
                                  "", "; ".join(notes)), flush=True)
    return held if loaded else None


if held_with(high) is None:
    sys.exit("does not load in %d KB" % high)
if held_with(low) is not None:
    print("loads in the lowest heap tried, %d KB" % low)
    sys.exit()
while high - low > 4:
    mid = (low + high) // 2
    if held_with(mid) is None:
        low = mid
    else:
        high = mid
print("needs %d KB (fails at %d KB)%s" % (high, low, ", image rebuilt each try" if rebuild else ""))
