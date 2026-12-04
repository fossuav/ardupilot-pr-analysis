#!/usr/bin/env python3
"""Main loop load (SYS_STATUS.load) and free memory for SECS seconds.

Usage: load.py SECS TAG
"""
import sys
import time

from mav import connect, set_intervals

secs, tag = float(sys.argv[1]), sys.argv[2]
m = connect()
set_intervals(m)
loads, free = [], []
t0 = time.time()
while time.time() - t0 < secs:
    msg = m.recv_match(type=["SYS_STATUS", "MEMINFO"], blocking=True, timeout=1)
    if msg is None:
        continue
    if msg.get_type() == "SYS_STATUS":
        loads.append(msg.load / 10.0)
    else:
        free.append(msg.freemem32)
loads.sort()
print(f"{tag}: main loop load mean {sum(loads) / len(loads):.1f}% median {loads[len(loads) // 2]:.1f}% "
      f"max {loads[-1]:.1f}% (n={len(loads)}); freemem32 min {min(free) if free else 0}")
