#!/usr/bin/env python3
"""Per AutoAcro move, the peak XKF4 velocity test ratio (and position, height)
as flown and in two Replay outputs, plus the replayed velocity's departure
from the flown one.

usage: replay_moves.py SOURCE.BIN ON.BIN OFF.BIN
SOURCE gives the moves (MSG "AutoAcro: move N/20 NAME") and the flown core 0
(XKF4/XKF1 C==0); the Replay outputs give their re-run core 0 at C==100.
"""
import math
import sys
from pymavlink import mavutil


def read(path, cores, want_msg=False):
    m = mavutil.mavlink_connection(path)
    xkf4, xkf1, moves = [], [], []
    while True:
        r = m.recv_match(type=['XKF4', 'XKF1', 'MSG'])
        if r is None:
            break
        t = r.TimeUS * 1e-6
        k = r.get_type()
        if k == 'MSG':
            if want_msg:
                moves.append((t, r.Message))
            continue
        if r.C not in cores:
            continue
        if k == 'XKF4':
            xkf4.append((t, r.SV, r.SP, r.SH))
        else:
            xkf1.append((t, r.VN, r.VE, r.VD))
    return xkf4, xkf1, moves


def segments(msgs):
    segs = []
    start = None
    for t, s in msgs:
        if s.startswith('AutoAcro: move ') and '/' in s:
            if start:
                segs.append((start[0], t, start[1]))
            start = (t, s[len('AutoAcro: move '):])
        elif start and s.startswith(('AutoAcro: aborted', 'AutoAcro: display complete',
                                     'AutoAcro: cancel', 'AutoAcro: EKF')):
            segs.append((start[0], t, start[1]))
            start = None
    if start:
        segs.append((start[0], start[0] + 5.0, start[1]))
    return segs


def peak(rows, a, b, i):
    v = [r[i] for r in rows if a <= r[0] <= b]
    return max(v) if v else float('nan')


def vdiff(x1a, x1b, a, b):
    # nearest-sample velocity difference between two XKF1 streams in [a, b]
    if not x1a or not x1b:
        return float('nan')
    j = 0
    worst = 0.0
    for t, vn, ve, vd in x1a:
        if t < a or t > b:
            continue
        while j + 1 < len(x1b) and abs(x1b[j + 1][0] - t) <= abs(x1b[j][0] - t):
            j += 1
        _, vn2, ve2, vd2 = x1b[j]
        worst = max(worst, math.sqrt((vn - vn2) ** 2 + (ve - ve2) ** 2 + (vd - vd2) ** 2))
    return worst


def main(src, on, off):
    f4, f1, msgs = read(src, {0}, want_msg=True)
    on4, on1, _ = read(on, {100})
    off4, off1, _ = read(off, {100})
    print(f'flown XKF4 rows {len(f4)}, replay on {len(on4)}, off {len(off4)}')
    segs = segments(msgs)
    if not segs:
        print('no AutoAcro moves found')
    hdr = f'{"t":>8} {"move":28s} {"SV flown":>8} {"SV on":>6} {"SV off":>6} | {"SP on":>5} {"SH on":>5} | {"dV on-flown":>11} {"dV on-off":>9}'
    print(hdr)
    for a, b, name in segs:
        print(f'{a:8.2f} {name[:28]:28s} {peak(f4, a, b, 1):8.2f} {peak(on4, a, b, 1):6.2f} {peak(off4, a, b, 1):6.2f} | '
              f'{peak(on4, a, b, 2):5.2f} {peak(on4, a, b, 3):5.2f} | {vdiff(on1, f1, a, b):11.2f} {vdiff(on1, off1, a, b):9.2f}')
    if segs:
        a, b = segs[-1][1], segs[-1][1] + 15
        print(f'{a:8.2f} {"15 s after the end":28s} {peak(f4, a, b, 1):8.2f} {peak(on4, a, b, 1):6.2f} {peak(off4, a, b, 1):6.2f} | '
              f'{peak(on4, a, b, 2):5.2f} {peak(on4, a, b, 3):5.2f} | {vdiff(on1, f1, a, b):11.2f} {vdiff(on1, off1, a, b):9.2f}')
    # whole armed flight
    t0, t1 = f4[0][0], f4[-1][0]
    print(f'{"whole log":>37s} {peak(f4, t0, t1, 1):8.2f} {peak(on4, t0, t1, 1):6.2f} {peak(off4, t0, t1, 1):6.2f} | '
          f'{peak(on4, t0, t1, 2):5.2f} {peak(on4, t0, t1, 3):5.2f} | {vdiff(on1, f1, t0, t1):11.2f} {vdiff(on1, off1, t0, t1):9.2f}')
    n_on = sum(1 for r in on4 if r[1] >= 1.0)
    n_off = sum(1 for r in off4 if r[1] >= 1.0)
    n_f = sum(1 for r in f4 if r[1] >= 1.0)
    print(f'XKF4 rows with SV >= 1: flown {n_f}, on {n_on}, off {n_off}')


if __name__ == '__main__':
    main(*sys.argv[1:4])
