#!/usr/bin/env python3
"""Read the first NBYTES of @SYS/flash.bin over the bench bridge (MAV_PORT).
ArduPilot reports 100000 for every @SYS file and pymavlink stops there, so
the size is overridden after the open. Usage: ftp_flash.py NBYTES LOCAL"""
import logging
import os
import sys
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtx_bench"))
import vtx  # noqa: E402
from pymavlink.mavftp import MAVFTP  # noqa: E402
nbytes, local = int(sys.argv[1]), sys.argv[2]
m = vtx.connect()
logging.basicConfig(level=logging.WARNING)
orig = MAVFTP._MAVFTP__handle_open_ro_reply


def patched(self, op, msg):
    ret = orig(self, op, msg)
    self.remote_file_size = nbytes
    self.requested_size = nbytes
    return ret


MAVFTP._MAVFTP__handle_open_ro_reply = patched
f = MAVFTP(m, m.target_system, m.target_component)
t0 = time.time()
f.cmd_get(["@SYS/flash.bin", local])
r = f.process_ftp_reply("OpenFileRO", timeout=1800)
print(f"get done in {time.time() - t0:.1f} s, error {r.error_code}, {os.path.getsize(local)} bytes")
