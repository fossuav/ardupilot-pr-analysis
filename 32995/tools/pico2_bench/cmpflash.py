#!/usr/bin/env python3
"""Compare a flash read-back with the bootloader and app images.
Usage: cmpflash.py READBACK BOOTLOADER.bin APP.bin APP_OFFSET"""
import sys
rb = open(sys.argv[1], "rb").read()
bl = open(sys.argv[2], "rb").read()
app = open(sys.argv[3], "rb").read()
off = int(sys.argv[4], 0)


def cmp(name, a, b):
    n = min(len(a), len(b))
    diffs = [i for i in range(n) if a[i] != b[i]]
    print(f"{name}: compared {n} bytes, {len(diffs)} differ" + (f", first at {diffs[0]:#x}" if diffs else ""))


cmp("bootloader", rb[:len(bl)], bl)
cmp("app", rb[off:off + len(app)], app)
print(f"read-back {len(rb)} bytes; app image {len(app)} bytes at {off:#x}")
