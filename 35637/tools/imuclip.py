#!/usr/bin/env python3
"""SITL Copter, instance 1: hover, step a bias onto IMU1's accel X, record what the EKF does.

usage: imufault.py RUNDIR EK3_OPTIONS BIAS_MSS
Writes RUNDIR/result.txt with the run's STATUSTEXTs; the DataFlash log is in RUNDIR/logs.
"""
import os
import subprocess
import sys
import time

from pymavlink import mavutil

WT = os.environ.get("AP_WORKTREE", os.path.expanduser("~/github/ardupilot-gpsdw"))
rundir, opt, bias = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
clipmode = len(sys.argv) > 4
os.makedirs(rundir, exist_ok=True)
sitl = subprocess.Popen([f"{WT}/build/sitl/bin/arducopter", "--model", "quad", "--speedup", "5", "-I1",
                         "--defaults", f"{WT}/Tools/autotest/default_params/copter.parm", "-w"],
                        cwd=rundir, stdout=open(f"{rundir}/sitl.log", "w"), stderr=subprocess.STDOUT)
out = open(f"{rundir}/result.txt", "w")
try:
    time.sleep(3)
    m = mavutil.mavlink_connection("tcp:127.0.0.1:5770", source_system=250, retries=50)
    m.wait_heartbeat(timeout=60)

    def setp(name, val):
        for _ in range(5):
            m.mav.param_set_send(m.target_system, m.target_component, name.encode(), val,
                                 mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
            r = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=3)
            if r is not None and r.param_id == name and abs(r.param_value - val) < 1e-3:
                return
        raise RuntimeError(f"set {name} failed")

    setp("EK3_OPTIONS", opt)
    setp("LOG_DISARMED", 1)
    if clipmode:
        setp("LOG_REPLAY", 1)
    msgs = []

    def pump(secs, until=None):
        t_end = time.time() + secs
        while time.time() < t_end:
            x = m.recv_match(blocking=True, timeout=0.5)
            if x is None:
                continue
            if x.get_type() == "STATUSTEXT":
                msgs.append(x.text)
            if until and until(x):
                return x
        return None

    # wait for the EKF to use GPS, then take off in GUIDED
    pump(90, lambda x: x.get_type() == "EKF_STATUS_REPORT" and (x.flags & 0x10) and
         any("using GPS" in s for s in msgs))
    pump(10)
    m.set_mode("GUIDED")
    for _ in range(20):
        m.arducopter_arm()
        if pump(2, lambda x: x.get_type() == "HEARTBEAT" and (x.base_mode & 128)):
            break
    m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
                            0, 0, 0, 0, 0, 0, 0, 20)
    pump(60, lambda x: x.get_type() == "GLOBAL_POSITION_INT" and x.relative_alt > 19000)
    pump(10)
    if clipmode:
        msgs.append("== NOISE ON ==")
        setp("SIM_ACC1_BIAS_X", bias)
        pump(2)
        setp("SIM_ACC1_BIAS_X", 0)
        msgs.append("== NOISE OFF ==")
        pump(15)
    else:
        msgs.append("== BIAS ON ==")
        setp("SIM_ACC1_BIAS_X", bias)
        pump(30)
    out.write("\n".join(msgs) + "\n")
except Exception as e:
    out.write(f"EXCEPTION {e}; sitl poll {sitl.poll()}\n")
    raise
finally:
    out.close()
    sitl.terminate()
    sitl.wait(timeout=20)
