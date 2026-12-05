#!/usr/bin/env python3
"""Read the first NBYTES of @SYS/flash.bin over the bench bridge.

pymavlink stops a get at the size the open reply reports, and ArduPilot
reports 100000 for every @SYS file, so the requested size is overridden
after the open.

Usage: ftp_read.py NBYTES LOCAL
"""
import logging
import sys
import time

from pymavlink import mavutil
from pymavlink.mavftp import MAVFTP

MAV = mavutil.mavlink
nbytes, local = int(sys.argv[1]), sys.argv[2]
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
t0 = time.time()
while time.time() - t0 < 30:
    hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
    if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
        m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
        break
else:
    sys.exit("no heartbeat")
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
print(f"get done in {time.time() - t0:.1f} s, error {r.error_code}")
