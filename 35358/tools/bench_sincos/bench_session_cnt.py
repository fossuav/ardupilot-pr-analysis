"""MAVLink side of the #35358 sincosf A/B on a motorless bench board (run with Windows Python).

  bench_session.py setup            save the settings it changes, park the card's scripts, install the RPM
                                    script, set the quad's notches and rate thread, reboot
  bench_session.py run TAG HASH     check the firmware and settings, force-arm, measure, disarm, pull the log
  bench_session.py restore          put the saved settings and scripts back, remove the RPM script, reboot

Environment: BENCH_PORT (COM29 or COM15), BENCH_KIND (h7: load from idle-thread windows in @SYS/threads.txt;
rp: hold armed until the SWD sampler drops the sentinel), BENCH_DIR (Windows path for this board's data).
"""
import json
import logging
import os
import re
import sys
import time

from pymavlink import mavutil
from pymavlink.mavftp import MAVFTP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mav  # noqa: E402

PORT = os.environ["BENCH_PORT"]
KIND = os.environ["BENCH_KIND"]
BASE = os.environ["BENCH_DIR"]
SAVED = os.path.join(BASE, "original_params.json")
PARKED_LIST = os.path.join(BASE, "parked_scripts.json")
LOCAL_SCRIPT = os.path.join(BASE, "notch_ab_rpm.lua")
REMOTE_SCRIPT = "APM/scripts/notch_ab_rpm.lua"
PARK_DIR = "APM/sincos_parked"
SENTINEL = os.path.join(BASE, "sampling_done")
MAX_ARMED_S = 240
MAX_BATT_MV = 5000
SETTLE_S = 14
WINDOWS = 4
WINDOW_S = 30
MAVC = mavutil.mavlink

# The RP2350 flight quad's notch set and rate thread, from its logs 12-15 (as in the 2026-11-24 H7 A/B).
# Motors armed at zero output, as a precaution against anything wired to the outputs: the ESC-telemetry
# notch takes its frequencies from the Lua RPM source, not throttle. Bidirectional DShot off, so the
# motorless ESCs cannot report 0 RPM over the injected values.
TEST = {"SCR_ENABLE": 1, "BRD_IDLE_STATS": 1, "FRAME_CLASS": 1, "FRAME_TYPE": 18, "MOT_SPIN_ARM": 0,
        "MOT_PWM_TYPE": 6, "SERVO_BLH_BDMASK": 0, "FSTRATE_ENABLE": 2, "FSTRATE_DIV": 2, "INS_GYRO_RATE": 2,
        "INS_FAST_SAMPLE": 1,
        "INS_HNTCH_ENABLE": 1, "INS_HNTCH_MODE": 3, "INS_HNTCH_FREQ": 40, "INS_HNTCH_BW": 10, "INS_HNTCH_ATT": 40,
        "INS_HNTCH_HMNCS": 15, "INS_HNTCH_OPTS": 22, "INS_HNTCH_REF": 1, "INS_HNTCH_FM_RAT": 1,
        "INS_HNTC2_ENABLE": 1, "INS_HNTC2_MODE": 0, "INS_HNTC2_FREQ": 110, "INS_HNTC2_BW": 40, "INS_HNTC2_ATT": 20,
        "INS_HNTC2_HMNCS": 1, "INS_HNTC2_OPTS": 0, "INS_HNTC2_REF": 1,
        "INS_HNTC3_ENABLE": 1, "INS_HNTC3_MODE": 0, "INS_HNTC3_FREQ": 350, "INS_HNTC3_BW": 75, "INS_HNTC3_ATT": 20,
        "INS_HNTC3_HMNCS": 9, "INS_HNTC3_OPTS": 0, "INS_HNTC3_REF": 1}
if KIND == "rp":
    # the analog OSD off core1, and no per-task timing, as on the 2026-11-23 bench
    TEST.update({"OSD_TYPE": 0, "SCHED_OPTIONS": 0})
    # COM15 has been a Simulation-on-Hardware board: its compass priorities name the simulator's compasses, its
    # GPS type is the simulator's and its battery monitor is off. The board's own values from
    # params-2026-12-07-before-sih.txt, so the EKF aligns on the real compass and the battery guard reads a voltage.
    TEST.update({"COMPASS_PRIO1_ID": 855305, "COMPASS_PRIO2_ID": 0, "COMPASS_PRIO3_ID": 0, "GPS1_TYPE": 1,
                 "BATT_MONITOR": 4})
if KIND == "f4":
    # On #35358's base the F405 saturates its 400 Hz main loop (SYS_STATUS load 1000) with a triple notch on its
    # 4 kHz gyro, even at 12 notches; at 2 kHz (INS_GYRO_RATE 1, the F405 setting chibios.h records as tested) the
    # quad's triple per-motor notch on two harmonics, 24 notches updated every loop, ran at a load of 522.
    # No scripting: the firmware carries the Lua RPM source in C++. Its own setting is MODE 3, OPTS 6, HMNCS 1.
    TEST = {"BRD_IDLE_STATS": 1, "MOT_SPIN_ARM": 0, "SERVO_BLH_BDMASK": 0, "INS_GYRO_RATE": 1,
            "INS_HNTCH_ENABLE": 1, "INS_HNTCH_MODE": 3, "INS_HNTCH_FREQ": 40, "INS_HNTCH_BW": 10,
            "INS_HNTCH_ATT": 40, "INS_HNTCH_HMNCS": 3, "INS_HNTCH_OPTS": 22, "INS_HNTCH_REF": 1,
            "INS_HNTCH_FM_RAT": 1, "INS_HNTC2_ENABLE": 0}
HOLD_ARMED = {"FS_THR_ENABLE": 0, "DISARM_DELAY": 0}
if KIND == "f4":
    # its battery failsafe is RTL at low and Land at critical voltage, and on USB power it fires and disarms
    HOLD_ARMED.update({"BATT_FS_LOW_ACT": 0, "BATT_FS_CRT_ACT": 0})
logging.basicConfig(level=logging.ERROR)


def say(*a):
    print(*a, flush=True)


def connect(timeout=90):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            m = mavutil.mavlink_connection(PORT, baud=115200, source_system=255, source_component=190)
        except Exception:
            time.sleep(1)
            continue
        t0 = time.time()
        while time.time() - t0 < 5:
            try:
                h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
            except Exception:
                break
            if h is not None and h.autopilot == MAVC.MAV_AUTOPILOT_ARDUPILOTMEGA:
                m.target_system, m.target_component = h.get_srcSystem(), h.get_srcComponent()
                return m
        try:
            m.close()
        except Exception:
            pass
        time.sleep(1)
    sys.exit("no heartbeat from the board")


def armed(m):
    for _ in range(20):
        h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if h is not None and h.autopilot == MAVC.MAV_AUTOPILOT_ARDUPILOTMEGA:
            return bool(h.base_mode & MAVC.MAV_MODE_FLAG_SAFETY_ARMED)
    return None


def set_checked(m, name, value):
    got = mav.param_set(m, name, value)
    if got is None or abs(got - value) > 1e-4:
        raise RuntimeError(f"{name} did not take {value}: read {got}")


def reboot(m):
    m.mav.command_long_send(m.target_system, m.target_component, MAVC.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN, 0,
                            1, 0, 0, 0, 0, 0, 0)
    time.sleep(0.5)
    try:
        m.close()
    except Exception:
        pass
    time.sleep(8)
    return connect()


def request(m, msg_id, name, tries=5):
    for _ in range(tries):
        m.mav.command_long_send(m.target_system, m.target_component, MAVC.MAV_CMD_REQUEST_MESSAGE, 0,
                                msg_id, 0, 0, 0, 0, 0, 0)
        r = m.recv_match(type=name, blocking=True, timeout=2)
        if r is not None:
            return r
    return None


def ftp_get(m, remote, local, timeout=300, quiet=False):
    f = MAVFTP(m, m.target_system, m.target_component)
    f.cmd_get([remote, local])
    ret = f.process_ftp_reply("get", timeout=timeout)
    ok = ret.error_code == 0 and os.path.exists(local)
    if not quiet:
        say(f"fetched {remote}: {'ok' if ok else 'FAILED'} {os.path.getsize(local) if os.path.exists(local) else 0} B")
    return ok


def listdir(m, d):
    f = MAVFTP(m, m.target_system, m.target_component)
    f.cmd_list([d])
    f.process_ftp_reply("ListDirectory", timeout=15)
    return [e.name for e in f.list_result if not e.is_dir and e.name not in (".", "..")]


def ftp_op(m, op, args, reply):
    f = MAVFTP(m, m.target_system, m.target_component)
    getattr(f, op)(args)
    return f.process_ftp_reply(reply, timeout=15).error_code


def battery_mv(m):
    s = request(m, 1, "SYS_STATUS")
    return None if s is None else s.voltage_battery


def setup():
    m = connect()
    if armed(m):
        sys.exit("board is armed")
    names = list(TEST) + list(HOLD_ARMED)
    if os.path.exists(SAVED):
        values = json.load(open(SAVED))
        added = {n: mav.param_get(m, n) for n in names if n not in values}
        if added:
            values.update(added)
            with open(SAVED, "w") as fh:
                json.dump(values, fh, indent=1)
        say("keeping the settings saved earlier" + (f", adding {added}" if added else ""))
    else:
        values = {n: mav.param_get(m, n) for n in names}
        missing = [n for n, v in values.items() if v is None]
        if missing:
            say(f"not present before setup (set after their enables): {missing}")
        with open(SAVED, "w") as fh:
            json.dump(values, fh, indent=1)
    # park every script on the card, so only the RPM source runs
    if KIND != "f4" and not os.path.exists(PARKED_LIST):
        present = [n for n in listdir(m, "APM/scripts") if n.endswith(".lua") and n != os.path.basename(REMOTE_SCRIPT)]
        say("scripts on the card:", present)
        if present:
            say("mkdir", PARK_DIR, ftp_op(m, "cmd_mkdir", [PARK_DIR], "CreateDirectory"))
        for n in present:
            rc = ftp_op(m, "cmd_rename", [f"APM/scripts/{n}", f"{PARK_DIR}/{n}"], "Rename")
            say(f"parked {n}: {rc}")
        with open(PARKED_LIST, "w") as fh:
            json.dump(present, fh)
        left = [n for n in listdir(m, "APM/scripts") if n.endswith(".lua")]
        if [n for n in left if n != os.path.basename(REMOTE_SCRIPT)]:
            sys.exit(f"scripts still in APM/scripts: {left}")
    if KIND != "f4":
        say("mkdir APM/scripts:", ftp_op(m, "cmd_mkdir", ["APM/scripts"], "CreateDirectory"))
        ok, _ = mav.ftp(m, "put", LOCAL_SCRIPT, REMOTE_SCRIPT)
        say("RPM script uploaded:", ok)
        if not ok:
            sys.exit("script upload failed")
    # two passes with a reboot between, as some parameters only exist once their enable has been through a boot
    for _ in range(2):
        for n, v in TEST.items():
            try:
                set_checked(m, n, v)
            except RuntimeError as e:
                say("pending:", e)
        m = reboot(m)
    bad = {n: mav.param_get(m, n) for n in TEST}
    bad = {n: got for n, got in bad.items() if got is None or abs(got - TEST[n]) > 1e-4}
    say("all test settings in place" if not bad else f"NOT set: {bad}")
    m.close()
    if bad:
        sys.exit(1)


def threads_load(m, local):
    if not ftp_get(m, "@SYS/threads.txt", local, timeout=20, quiet=True):
        return None
    text = open(local, errors="replace").read()
    r = re.search(r"ThreadsV3\s+LOAD=\s*([0-9.]+)%\s+PEAK=\s*([0-9.]+)%", text)
    return (float(r.group(1)), float(r.group(2))) if r else None


def run(tag, want_hash):
    outdir = os.path.join(BASE, tag)
    os.makedirs(outdir, exist_ok=True)
    if os.path.exists(SENTINEL):
        os.remove(SENTINEL)
    m = connect()
    v = request(m, 148, "AUTOPILOT_VERSION")
    git = bytes(v.flight_custom_version[:8]).decode(errors="replace").rstrip("\0") if v else None
    if git != want_hash:
        sys.exit(f"board runs {git}, wanted {want_hash}")
    for n, val in TEST.items():
        got = mav.param_get(m, n)
        if got is None or abs(got - val) > 1e-4:
            sys.exit(f"{n} is {got}, wanted {val}")
    mv = battery_mv(m)
    if mv is None or mv > MAX_BATT_MV:
        sys.exit(f"battery reads {mv} mV: not arming a board whose ESCs may be powered")
    st = request(m, 2, "SYSTEM_TIME")
    up = st.time_boot_ms * 0.001 if st else 0
    if up < 25:
        time.sleep(25 - up)
    texts, loads = [], []
    try:
        for n, val in HOLD_ARMED.items():
            set_checked(m, n, val)
        # the F4 boots in Loiter (INITIAL_MODE 5), which a forced arm still refuses without a position: Stabilize
        for _ in range(5):
            m.mav.command_long_send(m.target_system, m.target_component, MAVC.MAV_CMD_DO_SET_MODE, 0,
                                    MAVC.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 0, 0, 0, 0, 0, 0)
            h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=2)
            if h is not None and h.custom_mode == 0:
                break
        else:
            raise RuntimeError("could not switch to Stabilize")
        # a forced arm is still refused until the EKF has initialised
        is_armed = False
        for _ in range(20):
            res = mav.command(m, MAVC.MAV_CMD_COMPONENT_ARM_DISARM, 1, mav.FORCE)
            if res == 0 and armed(m):
                is_armed = True
                break
            time.sleep(2)
        if not is_armed:
            raise RuntimeError("board did not arm")
        say("ARMED")
        t0 = time.time()
        if KIND in ("h7", "f4", "rp"):
            time.sleep(SETTLE_S)
            threads_load(m, os.path.join(outdir, "threads_reset.txt"))
            for k in range(WINDOWS):
                tw = time.time()
                sysload = []
                while time.time() - tw < WINDOW_S:
                    r = m.recv_match(type=["STATUSTEXT", "SYS_STATUS"], blocking=True, timeout=0.2)
                    if r is not None and r.get_type() == "STATUSTEXT":
                        texts.append(r.text)
                    elif r is not None:
                        sysload.append(r.load * 0.1)
                ld = threads_load(m, os.path.join(outdir, f"threads_{k}.txt"))
                still = armed(m)
                loads.append(ld + (sorted(sysload)[len(sysload) // 2] if sysload else None, still) if ld else None)
                say(f"window {k}: load {ld}, SYS_STATUS load median {loads[-1][2] if ld else None} of {len(sysload)}, armed {still}")
                if not still:
                    raise RuntimeError("disarmed during the hold")
        else:
            while not os.path.exists(SENTINEL) and time.time() - t0 < MAX_ARMED_S:
                r = m.recv_match(type="STATUSTEXT", blocking=True, timeout=0.2)
                if r is not None:
                    texts.append(r.text)
            ftp_get(m, "@SYS/threads.txt", os.path.join(outdir, "threads_armed.txt"), timeout=20)
        say(f"held armed {time.time() - t0:.0f} s, still armed: {armed(m)}")
    finally:
        say("disarm result", mav.command(m, MAVC.MAV_CMD_COMPONENT_ARM_DISARM, 0, mav.FORCE))
        say("armed now:", armed(m))
        saved = json.load(open(SAVED))
        for n in HOLD_ARMED:
            set_checked(m, n, saved[n])
    with open(os.path.join(outdir, "loads.json"), "w") as fh:
        json.dump({"tag": tag, "hash": git, "loads": loads, "texts": sorted(set(texts))}, fh, indent=1)
    time.sleep(4)
    last = os.path.join(outdir, "LASTLOG.TXT")
    if ftp_get(m, "APM/LOGS/LASTLOG.TXT", last, timeout=20):
        num = int(open(last).read().strip())
        ftp_get(m, f"APM/LOGS/{num:08d}.BIN", os.path.join(outdir, "bench.BIN"))
    say("text while armed:", sorted(set(texts)))
    m.close()
    say("session done")


def restore():
    m = connect()
    if armed(m):
        sys.exit("board is armed")
    saved = json.load(open(SAVED))
    enables = [n for n in saved if n.endswith("_ENABLE") and n != "FS_THR_ENABLE"]
    for n, v in saved.items():
        if n not in enables and v is not None:
            try:
                set_checked(m, n, v)
            except RuntimeError as e:
                say("not restored yet:", e)
    for n in enables:
        if saved[n] is not None:
            set_checked(m, n, saved[n])
    if KIND != "f4":
        say("rm RPM script:", ftp_op(m, "cmd_rm", [REMOTE_SCRIPT], "RemoveFile"))
    parked = json.load(open(PARKED_LIST)) if os.path.exists(PARKED_LIST) else []
    for n in parked:
        say(f"unpark {n}:", ftp_op(m, "cmd_rename", [f"{PARK_DIR}/{n}", f"APM/scripts/{n}"], "Rename"))
    if parked:
        say("rmdir", PARK_DIR, ftp_op(m, "cmd_rmdir", [PARK_DIR], "RemoveDirectory"))
    m = reboot(m)
    # the enables went last, so a sub-parameter hidden until its enable took effect is written again now
    for n, v in saved.items():
        if v is not None and n not in enables:
            got = mav.param_get(m, n)
            if got is not None and abs(got - v) > 1e-4:
                set_checked(m, n, v)
    now = {n: mav.param_get(m, n) for n in saved if saved[n] is not None}
    wrong = {n: (now[n], saved[n]) for n in now if now[n] is None or abs(now[n] - saved[n]) > 1e-4}
    say("settings restored" if not wrong else f"NOT restored: {wrong}")
    m.close()


if __name__ == "__main__":
    {"setup": setup, "restore": restore}.get(sys.argv[1], lambda: run(sys.argv[2], sys.argv[3]))()
