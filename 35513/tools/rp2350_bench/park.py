#!/usr/bin/env python3
"""How long core1 is parked (in c1_xip_lockout_handler) while an image builds.

Usage: park.py SECS LO HI OUTFILE
Samples core1's DWT PCSR through OpenOCD's TCL port without halting it,
with a timestamp per sample, for SECS seconds; LO-HI (hex) is the park
handler's address range from the ELF. Prints the time parked and the
longest parked run, counted in samples and in seconds between the
timestamps of the samples either side of it.
"""
import socket
import sys
import time

SEP = b"\x1a"
secs, lo, hi, out = float(sys.argv[1]), int(sys.argv[2], 16), int(sys.argv[3], 16), sys.argv[4]
s = socket.create_connection(("127.0.0.1", 50001), timeout=10)


def tcl(cmd):
    s.sendall(cmd.encode() + SEP)
    buf = b""
    while not buf.endswith(SEP):
        buf += s.recv(65536)
    return buf[:-1].decode(errors="replace").strip()


samples = []
t0 = time.perf_counter()
while time.perf_counter() - t0 < secs:
    pc = int(tcl("rp2350.cm1 read_memory 0xE000101C 32 1"), 16)
    samples.append((time.perf_counter() - t0, pc))
with open(out, "w") as f:
    for t, pc in samples:
        f.write("%.6f %08x\n" % (t, pc))
parked = [lo <= pc < hi for _, pc in samples]
runs, start = [], None
for i, p in enumerate(parked):
    if p and start is None:
        start = i
    if not p and start is not None:
        runs.append((start, i - 1))
        start = None
if start is not None:
    runs.append((start, len(parked) - 1))
rate = len(samples) / samples[-1][0]
# a run spans at most from the sample before it to the sample after it
spans = [samples[min(b + 1, len(samples) - 1)][0] - samples[max(a - 1, 0)][0] for a, b in runs]
first = samples[runs[0][0]][0] if runs else 0
last = samples[runs[-1][1]][0] if runs else 0
print(f"{len(samples)} samples at {rate:.0f}/s; parked in {sum(parked)} ({100.0 * sum(parked) / len(samples):.2f}%), "
      f"~{sum(parked) / rate * 1000:.0f} ms; {len(runs)} parked runs between {first:.2f}s and {last:.2f}s; "
      f"longest run {max((b - a + 1 for a, b in runs), default=0)} samples, "
      f"at most {max(spans, default=0) * 1000:.1f} ms")
