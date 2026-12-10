"""Wait for the board's heartbeat and print its git hash and boot count."""
import sys, time
from pymavlink import mavutil
from pymavlink.dialects.v20 import ardupilotmega as mav2
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
t0 = time.time()
h = m.wait_heartbeat(timeout=float(sys.argv[1]) if len(sys.argv) > 1 else 60)
if not h:
    sys.exit("no heartbeat")
tb = time.time() - t0
ver = None
for _ in range(10):
    m.mav.heartbeat_send(6, 8, 0, 0, 0)
    m.mav.command_long_send(1, 1, mav2.MAV_CMD_REQUEST_MESSAGE, 0, 148, 0, 0, 0, 0, 0, 0)
    v = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=2)
    if v:
        ver = bytes(v.flight_custom_version[:8]).decode(errors="replace")
        break
m.mav.param_request_read_send(1, 1, b"STAT_BOOTCNT", -1)
p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=3)
print(f"heartbeat after {tb:.1f} s, version {ver}, STAT_BOOTCNT {p.param_value if p else '?'}")
