#!/usr/bin/env python3
"""Bidirectional DShot replies per output on a running RPI_UAVFC, over SWD.

  esc_replies.py BIN [SECONDS]

Checks the flash holds BIN, then samples RCOutput's erpm_errors and
erpm_clean_frames without halting the cores and prints the rate of good and
missing or bad replies for outputs 1-4. The firmware zeroes both counters
every 5 s. The offsets are for #32995 at 9312be5f and a137f5a41d: check them
against bdshot_count_reply() in the disassembly for any other build.
"""
import os
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "plane_profile"))
import ab  # noqa: E402
from tcl import tcl  # noqa: E402

RCOUT = 0x20029E7C
ERRORS, CLEAN = RCOUT + 0x140, RCOUT + 0x180
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 20

ab.start_openocd(os.path.join(HERE, "openocd.log"))
try:
    for op in (["verify", sys.argv[1], "0x10020000"], ["dhcsr"]):
        r = subprocess.run([sys.executable, os.path.join(ab.TOOLS, "tcl.py"), *op], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if op[0] == "verify" else r.stdout.strip())
    s = socket.create_connection(("127.0.0.1", 50001), timeout=15)

    def read(addr):
        return [int(w, 16) for w in tcl(s, f"rp2350.cm0 read_memory {addr:#x} 16 4").split()]

    total = {ERRORS: [0] * 4, CLEAN: [0] * 4}
    last = {a: read(a) for a in total}
    t0 = time.time()
    n = 0
    while time.time() - t0 < secs:
        time.sleep(0.05)
        n += 1
        for a, acc in total.items():
            v = read(a)
            for i in range(4):
                acc[i] += v[i] - last[a][i] if v[i] >= last[a][i] else v[i]
            last[a] = v
    dt = time.time() - t0
    s.close()
    print(f"{n} samples in {dt:.1f} s")
    for i in range(4):
        good, bad = total[CLEAN][i], total[ERRORS][i]
        pct = 100 * good / (good + bad) if good + bad else 0
        print(f"output {i + 1}: good {good / dt:7.1f}/s  missing or bad {bad / dt:7.1f}/s  {pct:6.2f}% good")
finally:
    ab.release_openocd()
