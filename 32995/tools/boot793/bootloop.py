"""Reboot the board N times over MAVLink (each boot runs the bootloader, then the app).

Per boot: heartbeat gone, heartbeat back, git hash from AUTOPILOT_VERSION. At the end,
STAT_BOOTCNT against the start and the pre-arm report scanned for internal errors.
"""
import sys
import time
from pymavlink import mavutil
from pymavlink.dialects.v20 import ardupilotmega as mav2

n = int(sys.argv[1])
m = mavutil.mavlink_connection("tcpin:0.0.0.0:5770", source_system=255, source_component=190)
m.wait_heartbeat(timeout=30)


def beat():
    m.mav.heartbeat_send(6, 8, 0, 0, 0)


def pget(name):
    for _ in range(10):
        beat()
        m.mav.param_request_read_send(1, 1, name.encode(), -1)
        t0 = time.time()
        while time.time() - t0 < 2:
            p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
            if p and p.param_id == name:
                return p.param_value
    return None


def version():
    for _ in range(10):
        beat()
        m.mav.command_long_send(1, 1, mav2.MAV_CMD_REQUEST_MESSAGE, 0, 148, 0, 0, 0, 0, 0, 0)
        v = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=2)
        if v:
            return bytes(v.flight_custom_version[:8]).decode(errors="replace")
    return None


def wait_heartbeat(timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        beat()
        h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if h and h.get_srcSystem() == 1 and h.get_srcComponent() == 1:
            return time.time() - t0
    return None


start = pget("STAT_BOOTCNT")
print(f"STAT_BOOTCNT {start}, running {version()}")
ok = 0
for i in range(n):
    m.mav.command_long_send(1, 1, mav2.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0, 1, 0, 0, 0, 0, 0, 0)
    t0 = time.time()
    # heartbeat gone for at least 2 s
    last = time.time()
    while time.time() - last < 2 and time.time() - t0 < 15:
        h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=0.5)
        if h and h.get_srcComponent() == 1:
            last = time.time()
    back = wait_heartbeat(40)
    ver = version() if back is not None else None
    tot = time.time() - t0
    good = back is not None and ver is not None
    ok += good
    print(f"  boot {i + 1}: heartbeat back {tot:.1f} s after the command, version {ver}"
          + ("" if good else "  <-- FAILED"))
    time.sleep(3)
end = pget("STAT_BOOTCNT")
print(f"{ok} of {n} boots came back; STAT_BOOTCNT {start} -> {end}")
texts = []
m.mav.command_long_send(1, 1, mav2.MAV_CMD_RUN_PREARM_CHECKS, 0, 0, 0, 0, 0, 0, 0, 0)
t0 = time.time()
while time.time() - t0 < 4:
    beat()
    s = m.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
    if s:
        texts.append(s.text)
interr = [t for t in texts if "nternal" in t]
print("pre-arm:", "; ".join(texts) if texts else "(none)")
print("internal errors:", interr if interr else "none reported")
