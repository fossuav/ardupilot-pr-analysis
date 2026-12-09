#!/usr/bin/env python3
"""Drop the replayed XKF4 and XKFA records from a Replay output log.

Replay copies the source log's FMT records, and the SFD beta that flew this
log wrote XKF4 and XKFA longer than master does (45 and 42 bytes against 44
and 29). The replayed cores (C >= 100) write master's lengths under the
beta's FMT, so a reader loses step after each one and skips the record that
follows, the replayed XKF1. This walks the file by record, sizes those two
types by their core byte, and writes every other record unchanged.

usage: clean_bin.py IN.BIN OUT.BIN
"""
import struct
import sys

HEAD = b"\xa3\x95"
FMT_TYPE, FMT_LEN = 128, 89
MASTER_LEN = {"XKF4": 44, "XKFA": 29}

data = open(sys.argv[1], "rb").read()
out = bytearray()
lengths = {FMT_TYPE: FMT_LEN}
names = {}
pos = 0
dropped = 0
resyncs = 0
while pos + 3 <= len(data):
    if data[pos:pos + 2] != HEAD:
        nxt = data.find(HEAD, pos + 1)
        if nxt < 0:
            break
        resyncs += 1
        pos = nxt
        continue
    t = data[pos + 2]
    if t == FMT_TYPE:
        rec = data[pos:pos + FMT_LEN]
        typ, length = rec[3], rec[4]
        name = rec[5:9].rstrip(b"\x00").decode("ascii", "replace")
        lengths[typ] = length
        names[typ] = name
        out += rec
        pos += FMT_LEN
        continue
    if t not in lengths:
        nxt = data.find(HEAD, pos + 1)
        if nxt < 0:
            break
        resyncs += 1
        pos = nxt
        continue
    n = lengths[t]
    name = names.get(t)
    if name in MASTER_LEN and data[pos + 11] >= 100:
        pos += MASTER_LEN[name]
        dropped += 1
        continue
    out += data[pos:pos + n]
    pos += n
open(sys.argv[2], "wb").write(out)
print("%s: dropped %d replayed XKF4/XKFA records, %d resyncs" % (sys.argv[2], dropped, resyncs))
