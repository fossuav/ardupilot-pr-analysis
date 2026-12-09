#!/usr/bin/env python3
"""Compare the #34933 Replay runs: covariance breaks, refused fusions, and what they do.

usage: analyze.py [LABEL...]      (reads run/LABEL/ff.csv and run/LABEL/logs/*.BIN)
       analyze.py --identical A B  (XKF1/XKV1 of two runs field for field)
Times are the log's TimeUS in seconds (the IMU sample time in ff.csv).
"""
import csv
import glob
import math
import os
import sys
from collections import Counter

from pymavlink import mavutil

R = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(R, "logs", "q25-5b70.bin")
ARM_S, DISARM_S = 10.9, 35.7      # armed and disarmed, from the flight's ARM records
RUNAWAY = (29.0, 32.0)            # stick fully down, the EKF reads a descent
POSTCRASH_S = 41.0                # on the ground after the crash, before the re-arm attempts


def read_bin(path, types):
    m = mavutil.mavlink_connection(path, robust_parsing=True)
    out = {t: [] for t in types}
    while True:
        msg = m.recv_match(type=types)
        if msg is None:
            break
        out[msg.get_type()].append(msg.to_dict())
    return out


def out_bin(label):
    p = os.path.join(R, "run", label, "clean.BIN")
    return p if os.path.exists(p) else None


def ff_rows(label):
    with open(os.path.join(R, "run", label, "ff.csv")) as f:
        return [dict(r, t=int(r["t_ms"]) * 1e-3, core=int(r["core"]), refused=int(r["refused"]),
                     pd=int(r["pd"]), minpiv=float(r["minpiv"])) for r in csv.DictReader(f)]


def at(rows, field, t_s):
    best = None
    for r in rows:
        if r["TimeUS"] * 1e-6 <= t_s:
            best = r
        else:
            break
    return best[field] if best else float("nan")


def slope(rows, field, t0, t1, scale=1.0):
    pts = [(r["TimeUS"] * 1e-6, r[field] * scale) for r in rows if t0 <= r["TimeUS"] * 1e-6 <= t1]
    if len(pts) < 2:
        return float("nan")
    n = len(pts)
    mt = sum(p[0] for p in pts) / n
    mv = sum(p[1] for p in pts) / n
    return sum((p[0] - mt) * (p[1] - mv) for p in pts) / sum((p[0] - mt) ** 2 for p in pts)


def summarise(label, src):
    rows = ff_rows(label)
    cores = sorted({r["core"] for r in rows})
    print("== %s  (%d fusions logged, cores %s)" % (label, len(rows), cores))
    for c in cores:
        cr = [r for r in rows if r["core"] == c]
        bad = [r for r in cr if r["pd"] == 0]
        first_bad = bad[0] if bad else None
        ref = [r for r in cr if r["refused"]]
        ref_flight = [r for r in ref if r["t"] <= DISARM_S]
        print("  core %d: P indefinite after %d of %d fusions; first at %s" % (
            c, len(bad), len(cr),
            "%.3f s (%s)" % (first_bad["t"], first_bad["fn"]) if first_bad else "never"))
        early = [r for r in bad if r["t"] < ARM_S - 2]
        late = [r for r in bad if r["t"] >= ARM_S - 2]
        if early:
            print("          before launch: %d indefinite, pivots %.2g to %.2g" % (len(early), min(r["minpiv"] for r in early), max(r["minpiv"] for r in early)))
        print("          from %.1f s: %d indefinite; first at %s" % (ARM_S - 2, len(late), "%.3f s after %s, pivot %.3g" % (late[0]["t"], late[0]["fn"], late[0]["minpiv"]) if late else "never"))
        print("          refused %d to disarm at %.1f s, %d to the end of the log" % (len(ref_flight), DISARM_S, len(ref)))
        if ref:
            print("          refused by caller: %s" % ", ".join("%s %d" % kv for kv in Counter(r["fn"] for r in ref).most_common()))
            print("          first refusal %.3f s (%s, state %s)" % (ref[0]["t"], ref[0]["fn"], ref[0]["state"]))
    b = out_bin(label)
    if not b:
        print("  no Replay output log")
        return
    d = read_bin(b, ["XKF1", "XKV1", "XKV2"])
    x1 = [r for r in d["XKF1"] if r["C"] == 100]
    v1 = [r for r in d["XKV1"] if r["C"] == 100]
    dcm = src["DCM"]
    baro = [r for r in src["BARO"] if r.get("I", 0) == 0]
    vmax = max((r["V09"] for r in v1 if ARM_S <= r["TimeUS"] * 1e-6 <= DISARM_S), default=float("nan"))
    print("  height variance XKV1.V09: max %.3g m^2 in flight, %.3g at 32 s" % (vmax, at(v1, "V09", 32.0)))
    ekf_climb = slope(x1, "PD", *RUNAWAY, scale=-1.0)
    baro_climb = slope(baro, "Alt", *RUNAWAY)
    print("  climb %.0f-%.0f s: EKF %+.2f m/s, baro %+.2f m/s" % (RUNAWAY[0], RUNAWAY[1], ekf_climb, baro_climb))
    # attitude against DCM on the ground after the crash, the pre-arm comparison
    diffs = []
    di = 0
    for r in x1:
        t = r["TimeUS"] * 1e-6
        if t < POSTCRASH_S:
            continue
        while di + 1 < len(dcm) and dcm[di + 1]["TimeUS"] <= r["TimeUS"]:
            di += 1
        if not dcm:
            break
        dr = abs(r["Roll"] - dcm[di]["Roll"])
        dp = abs(r["Pitch"] - dcm[di]["Pitch"])
        diffs.append(max(dr, dp))
    if diffs:
        print("  after %.0f s, EKF roll/pitch against DCM: max %.1f deg, median %.1f deg" % (
            POSTCRASH_S, max(diffs), sorted(diffs)[len(diffs) // 2]))
    last = x1[-1]
    print("  gyro bias at the end of the log: X %+.2f Y %+.2f Z %+.2f deg/s" % (last["GX"], last["GY"], last["GZ"]))


def identical(a, b):
    da = read_bin(out_bin(a), ["XKF1", "XKV1", "XKV2"])
    db = read_bin(out_bin(b), ["XKF1", "XKV1", "XKV2"])
    for t in da:
        ra = [{k: v for k, v in r.items() if k != "mavpackettype"} for r in da[t] if r["C"] >= 100]
        rb = [{k: v for k, v in r.items() if k != "mavpackettype"} for r in db[t] if r["C"] >= 100]
        same = ra == rb
        print("%s: %d vs %d rows, %s" % (t, len(ra), len(rb), "identical" if same else "DIFFER"))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--identical"]:
        identical(sys.argv[2], sys.argv[3])
        sys.exit(0)
    src = read_bin(SRC, ["DCM", "BARO"])
    for label in sys.argv[1:] or ["A_pre33498", "B_post33498", "C_base34933", "D_34933"]:
        summarise(label, src)
