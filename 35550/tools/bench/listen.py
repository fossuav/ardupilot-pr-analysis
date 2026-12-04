# print STATUSTEXT and MEMINFO from a bridge port for a while, sending a GCS heartbeat so the link counts as active
import sys, time
from pymavlink import mavutil
MAV = mavutil.mavlink
port, secs = sys.argv[1], float(sys.argv[2])
m = mavutil.mavlink_connection("tcpin:0.0.0.0:%s" % port, source_system=255, source_component=190)
t0 = time.time()
last_hb = last_mem = 0
while time.time() - t0 < secs:
    if time.time() - last_hb > 1:
        m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
        last_hb = time.time()
    x = m.recv_match(type=["STATUSTEXT", "MEMINFO", "SYS_STATUS"], blocking=True, timeout=0.5)
    if x is None:
        continue
    if x.get_type() == "STATUSTEXT":
        print("%6.1f %s" % (time.time() - t0, x.text), flush=True)
    elif time.time() - last_mem > 10:
        if x.get_type() == "MEMINFO":
            print("%6.1f MEMINFO freemem %u freemem32 %u" % (time.time() - t0, x.freemem, getattr(x, "freemem32", 0)), flush=True)
            last_mem = time.time()
