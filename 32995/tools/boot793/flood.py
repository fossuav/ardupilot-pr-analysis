"""Toggle MAV1_EXTRA3 N times, each save acknowledged, and leave it at its original value."""
import sys
import time
from pymavlink import mavutil
from pymavlink.dialects.v20 import ardupilotmega as mav2

n = int(sys.argv[1])
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
m.wait_heartbeat(timeout=30)
orig_first = None


def pget(name):
    for _ in range(5):
        m.mav.param_request_read_send(1, 1, name.encode(), -1)
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        while p and p.param_id != name:
            p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        if p:
            return p.param_value
    return None


def pset(name, val):
    for _ in range(5):
        m.mav.param_set_send(1, 1, name.encode(), val, mav2.MAV_PARAM_TYPE_INT16)
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        while p and p.param_id != name:
            p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        if p and p.param_value == val:
            return True
    return False


orig = pget("MAV1_EXTRA3")
print("MAV1_EXTRA3 is", orig)
fails = 0
t0 = time.time()
for i in range(n):
    m.mav.heartbeat_send(6, 8, 0, 0, 0)
    if not pset("MAV1_EXTRA3", orig + 1 if i % 2 == 0 else orig):
        fails += 1
if not pset("MAV1_EXTRA3", orig):
    fails += 1
el = time.time() - t0
print(f"{n} saves in {el:.1f} s ({n / el:.0f}/s), {fails} unacknowledged, MAV1_EXTRA3 now {pget('MAV1_EXTRA3')}")
m.mav.request_data_stream_send(1, 1, 0, 4, 1)
time.sleep(2)
