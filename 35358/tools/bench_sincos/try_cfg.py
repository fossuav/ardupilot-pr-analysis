"""Set parameters (no reply needed), reboot, then report SYS_STATUS load: try_cfg.py PORT NAME=VALUE..."""
import logging, statistics, sys, time
from pymavlink import mavutil
logging.basicConfig(level=logging.ERROR)
M = mavutil.mavlink
def conn():
    for _ in range(60):
        try:
            m = mavutil.mavlink_connection(sys.argv[1], baud=115200, source_system=255, source_component=190)
            h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=3)
            if h:
                m.target_system, m.target_component = h.get_srcSystem(), h.get_srcComponent()
                return m
            m.close()
        except Exception:
            pass
        time.sleep(1)
    sys.exit("no heartbeat")
m = conn()
for kv in sys.argv[2:]:
    k, v = kv.split("=")
    for _ in range(3):
        m.mav.param_set_send(m.target_system, m.target_component, k.encode(), float(v), M.MAV_PARAM_TYPE_REAL32)
        time.sleep(0.3)
if len(sys.argv) > 2:
    m.mav.command_long_send(m.target_system, m.target_component, M.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
    time.sleep(0.5); m.close(); time.sleep(25); m = conn()
loads, texts = [], set()
t0 = time.time()
while time.time() - t0 < 12:
    m.mav.command_long_send(m.target_system, m.target_component, 512, 0, 1, 0, 0, 0, 0, 0, 0)
    r = m.recv_match(type=["SYS_STATUS", "STATUSTEXT"], blocking=True, timeout=1)
    if r is not None:
        if r.get_type() == "SYS_STATUS":
            loads.append(r.load)
        else:
            texts.add(r.text)
    time.sleep(0.4)
print(" ".join(sys.argv[2:]) or "(as is)", "-> load median", statistics.median(loads) if loads else None, "n", len(loads), sorted(texts))
