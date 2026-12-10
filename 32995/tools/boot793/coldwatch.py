"""Log every boot of the bench board: heartbeat gaps, git hash, STAT_BOOTCNT, internal errors.

Runs for DURATION seconds (default 1800), printing one line per boot it sees.
"""
import sys
import time
from pymavlink import mavutil
from pymavlink.dialects.v20 import ardupilotmega as mav2

dur = float(sys.argv[1]) if len(sys.argv) > 1 else 1800
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def query():
    ver = cnt = None
    texts = []
    for _ in range(10):
        m.mav.heartbeat_send(6, 8, 0, 0, 0)
        m.mav.command_long_send(1, 1, mav2.MAV_CMD_REQUEST_MESSAGE, 0, 148, 0, 0, 0, 0, 0, 0)
        v = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=2)
        if v:
            ver = bytes(v.flight_custom_version[:8]).decode(errors="replace")
            break
    for _ in range(5):
        m.mav.param_request_read_send(1, 1, b"STAT_BOOTCNT", -1)
        p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
        if p and p.param_id == "STAT_BOOTCNT":
            cnt = p.param_value
            break
    m.mav.command_long_send(1, 1, mav2.MAV_CMD_RUN_PREARM_CHECKS, 0, 0, 0, 0, 0, 0, 0, 0)
    t0 = time.time()
    while time.time() - t0 < 3:
        s = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
        if s:
            texts.append(s.text)
    interr = [t for t in texts if "nternal" in t]
    return ver, cnt, interr


t_start = time.time()
last_hb = None
boots = 0
log("watching for boots")
while time.time() - t_start < dur:
    m.mav.heartbeat_send(6, 8, 0, 0, 0)
    h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
    now = time.time()
    if h and h.get_srcSystem() == 1 and h.get_srcComponent() == 1:
        if last_hb is None or now - last_hb > 3:
            gap = "first heartbeat" if last_hb is None else f"after {now - last_hb:.1f} s without heartbeat"
            ver, cnt, interr = query()
            if last_hb is not None:
                boots += 1
            log(f"board up ({gap}): version {ver}, STAT_BOOTCNT {cnt}, internal errors: "
                + (", ".join(interr) if interr else "none"))
            now = time.time()
        last_hb = now
log(f"done: {boots} boots seen")
