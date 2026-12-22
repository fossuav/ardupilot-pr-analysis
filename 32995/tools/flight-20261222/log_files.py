#!/usr/bin/env python3
"""Write out the files a DataFlash log carries in FILE messages.

usage: log_files.py LOG OUTDIR
"""
import os
import sys
from collections import defaultdict
from pymavlink import mavutil


def main(path, outdir):
    m = mavutil.mavlink_connection(path)
    files = defaultdict(dict)
    while True:
        r = m.recv_match(type='FILE')
        if r is None:
            break
        name = r.FileName if isinstance(r.FileName, str) else r.FileName.decode(errors='replace')
        data = r.Data if isinstance(r.Data, (bytes, bytearray)) else bytes(r.Data, 'latin-1')
        files[name][r.Offset] = data[:r.Length]
    os.makedirs(outdir, exist_ok=True)
    for name, chunks in files.items():
        blob = b''.join(chunks[o] for o in sorted(chunks))
        safe = name.strip('/').replace('/', '_')
        with open(os.path.join(outdir, safe), 'wb') as f:
            f.write(blob)
        print(f'{name}: {len(blob)} bytes')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
