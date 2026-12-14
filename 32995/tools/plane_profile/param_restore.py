#!/usr/bin/env python3
"""Restore parameters from a NAME VALUE file over MAVLink (bridge on tcpin:5770).

  [MAV_PORT=5791] param_restore.py FILE [--dry-run]

Fetches every parameter, then sends PARAM_SET for each one in FILE whose
value differs, and reads it back. Skips STAT_*, the read-only device IDs
(*_ID, *_DEVID, *_DEV_ID), FORMAT_VERSION, and names the board does not
have (listed, as they may appear only after an enable parameter and a
reboot). Prints a summary; exits 0.
"""
import math
import os
import re
import sys
import time

from pymavlink import mavutil

MAV = mavutil.mavlink
SKIP = re.compile(r"^(STAT_.*|FORMAT_VERSION|SYSID_SW_MREV|.*_ID|.*_DEVID|.*_DEV_ID|.*_DEVID\d|.*_ID\d|INS_.*_ID\d?)$")


def connect():
    m = mavutil.mavlink_connection("tcpin:0.0.0.0:%s" % os.environ.get("MAV_PORT", "5770"),
                                    source_system=255, source_component=190)
    end = time.time() + 40
    while time.time() < end:
        hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=1)
        if hb and hb.type != MAV.MAV_TYPE_GCS and hb.autopilot == MAV.MAV_AUTOPILOT_ARDUPILOTMEGA:
            m.target_system, m.target_component = hb.get_srcSystem(), hb.get_srcComponent()
            return m
    sys.exit("no heartbeat")


def fetch_all(m):
    for attempt in range(3):
        m.mav.param_request_list_send(m.target_system, m.target_component)
        got, total, last = {}, None, time.time()
        while time.time() - last < 4:
            p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.5)
            if p is None:
                continue
            last = time.time()
            got[p.param_id] = (p.param_value, p.param_type)
            total = p.param_count
            if total and len(got) >= total:
                return got
        if total and len(got) >= total:
            return got
    # fill gaps by index is overkill here: report what was fetched
    print(f"warning: fetched {len(got)} of {total}")
    return got


def same(a, b):
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)


def set_param(m, name, value, ptype):
    for _ in range(4):
        m.mav.param_set_send(m.target_system, m.target_component, name.encode(), value, ptype)
        end = time.time() + 1.5
        while time.time() < end:
            p = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.3)
            if p is not None and p.param_id == name:
                return p.param_value
    return None


def main():
    path = sys.argv[1]
    dry = "--dry-run" in sys.argv
    want = {}
    for line in open(path):
        parts = line.split()
        if len(parts) == 2:
            want[parts[0]] = float(parts[1])
    m = connect()
    have = fetch_all(m)
    skipped = sorted(k for k in want if SKIP.match(k))
    missing = sorted(k for k in want if k not in have and not SKIP.match(k))
    todo = [(k, v) for k, v in sorted(want.items())
            if k in have and not SKIP.match(k) and not same(have[k][0], v)]
    print(f"file {len(want)}, board {len(have)}, to set {len(todo)}, skipped {len(skipped)}, not on board {len(missing)}")
    failed = []
    for k, v in todo:
        if dry:
            print(f"  would set {k} {have[k][0]:g} -> {v:g}")
            continue
        back = set_param(m, k, v, have[k][1])
        ok = back is not None and same(back, v)
        print(f"  {k} {have[k][0]:g} -> {v:g}{'' if ok else '  FAILED (read back %r)' % back}")
        if not ok:
            failed.append(k)
    if missing:
        print("not on board:", " ".join(missing))
    print("skipped:", " ".join(skipped))
    if failed:
        print("FAILED:", " ".join(failed))


if __name__ == "__main__":
    main()
