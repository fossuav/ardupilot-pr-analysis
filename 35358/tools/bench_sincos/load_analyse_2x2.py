#!/usr/bin/env python3
"""Analyse the H7 or F4 sincosf A/B: CPU load from idle-thread windows (@SYS/threads.txt), and PM from the log.

usage: load_analyse.py DATA_DIR
"""
import glob
import json
import os
import re
import statistics as st
import sys

from pymavlink import DFReader

BASE = sys.argv[1]
TAGS = "AHRZN"


def log_stats(path):
    log = DFReader.DFReader_binary(path, zero_time_base=False)
    pm, arm = [], []
    while True:
        m = log.recv_match(type=["PM", "ARM"])
        if m is None:
            break
        (pm if m.get_type() == "PM" else arm).append(m)
    t_arm = [m.TimeUS for m in arm if m.ArmState]
    t_dis = [m.TimeUS for m in arm if not m.ArmState]
    lo = (t_arm[0] if t_arm else 0) + 20e6
    hi = t_dis[-1] if t_dis else float("inf")
    w = [m for m in pm if lo <= m.TimeUS <= hi]
    return {"pm_load": st.median(m.Load for m in w) * 0.1, "nlon": sum(m.NLon for m in w),
            "maxt_ms": max(m.MaxT for m in w) * 1e-3, "n_pm": len(w)}


rows = []
for d in sorted(glob.glob(f"{BASE}/run*"), key=lambda x: int(re.search(r"run(\d+)", x).group(1))):
    run = os.path.basename(d)
    tag = run[-1]
    j = json.load(open(f"{d}/loads.json"))
    loads = [x[0] for x in j["loads"] if x]
    if len(loads) != 4 or any(len(x) > 3 and not x[3] for x in j["loads"] if x):
        print(f"{run}: incomplete or disarmed windows, skipped: {j['loads']}")
        continue
    row = {"run": run, "tag": tag, "load": st.mean(loads), "loads": loads}
    if os.path.exists(f"{d}/bench.BIN"):
        row.update(log_stats(f"{d}/bench.BIN"))
    else:
        row.update({"pm_load": float("nan"), "nlon": float("nan"), "maxt_ms": float("nan"), "n_pm": 0})
    rows.append(row)
    print(f"{run}: idle-stat load {row['load']:.2f}% (windows {', '.join(f'{x:.1f}' for x in loads)}), "
          f"PM.Load median {row['pm_load']:.1f}%, NLon {row['nlon']}, MaxT {row['maxt_ms']:.2f} ms, PM n {row['n_pm']}")

print("\nby build: mean of boots (min-max) [change from A]")
for label, key in (("CPU busy, idle-thread stats", "load"), ("PM.Load median", "pm_load"), ("long loops (NLon)", "nlon")):
    parts, base = [], None
    for t in TAGS:
        v = [r[key] for r in rows if r["tag"] == t]
        if not v:
            continue
        m = st.mean(v)
        base = m if t == "A" else base
        parts.append(f"{t} {m:6.2f} ({min(v):.2f}-{max(v):.2f})" + ("" if t == "A" else f" [{m - base:+.2f}]"))
    print(f"  {label:28s} " + "   ".join(parts))
