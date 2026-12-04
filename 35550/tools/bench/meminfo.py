# request MEMINFO a few times through the bridge on PORT and print free memory
import sys, time
from pymavlink import mavutil
MAV = mavutil.mavlink
m = mavutil.mavlink_connection("tcpin:0.0.0.0:%s" % sys.argv[1], source_system=255, source_component=190)
t0 = time.time()
while time.time() - t0 < 30:
    hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
    if hb and hb.type != MAV.MAV_TYPE_GCS:
        m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
        break
for i in range(3):
    m.mav.heartbeat_send(MAV.MAV_TYPE_GCS, MAV.MAV_AUTOPILOT_INVALID, 0, 0, 0)
    m.mav.command_long_send(m.target_system, m.target_component, MAV.MAV_CMD_REQUEST_MESSAGE, 0,
                            MAV.MAVLINK_MSG_ID_MEMINFO, 0, 0, 0, 0, 0, 0)
    x = m.recv_match(type="MEMINFO", blocking=True, timeout=3)
    print("MEMINFO freemem %s freemem32 %s" % (x.freemem, x.freemem32) if x else "no MEMINFO")
    time.sleep(1)
