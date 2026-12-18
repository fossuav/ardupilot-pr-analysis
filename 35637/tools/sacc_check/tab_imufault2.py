#!/usr/bin/env python3
"""Tabulate the SITL IMU-fault runs: lane switch delay, failsafes, peak SV per lane.

usage: imufault_tab_final.py RUNS_DIR
"""
import os
import sys

from pymavlink import mavutil

H = sys.argv[1]  # directory holding off-N/ and on-N/ runs from imufault.py
print("run       bias  lane switch after  failsafe/mode msgs                     peak SV lane0  lane1  (30 s after the step)")
import glob
runs = []
for run in glob.glob(f"{H}/imu-*-*-r*/"):
    _, o, b, r = os.path.basename(run.rstrip("/")).split("-")
    runs.append((int(b), o, r, run))
for b, o, r, run in sorted(runs):
    if True:
        d = run + "logs/00000001.BIN"
        if not os.path.exists(d):
            continue
        m = mavutil.mavlink_connection(d)
        t0 = None
        sw = None
        notes = []
        sv = {0: 0.0, 1: 0.0}
        while True:
            x = m.recv_match(type=["PARM", "MSG", "XKF4", "MODE"])
            if x is None:
                break
            t = x.TimeUS * 1e-6
            if x.get_type() == "PARM" and x.Name == "SIM_ACC1_BIAS_X" and x.Value != 0 and t0 is None:
                t0 = t
            if t0 is None or t > t0 + 30:
                continue
            if x.get_type() == "MSG":
                if "lane switch" in x.Message and sw is None:
                    sw = t - t0
                elif any(k in x.Message.lower() for k in ("failsafe", "variance", "glitch")):
                    notes.append(f"{t - t0:.1f}s {x.Message[:30]}")
            elif x.get_type() == "MODE":
                notes.append(f"{t - t0:.1f}s mode {x.Mode}")
            elif x.get_type() == "XKF4" and x.C in sv:
                sv[x.C] = max(sv[x.C], x.SV)
        swt = f"{sw:.2f} s" if sw is not None else "none"
        print(f"{o:3s} {r}  {b:4d}  {swt:17s}  {'; '.join(notes)[:52]:52s}  {sv[0]:5.2f}  {sv[1]:5.2f}")
