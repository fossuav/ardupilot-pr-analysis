#!/usr/bin/env python3
"""Port health summary for an RP2350 alpha log: load, XIP, rate loop, logging,
ESC errors, memory, stacks, RC link, battery, and baro against EKF and GPS
height in level flight. Times are seconds from the first message.

usage: health.py LOG
"""
import sys
from collections import defaultdict
from pymavlink import mavutil


def pct(vals, p):
    if not vals:
        return float('nan')
    s = sorted(vals)
    return s[min(len(s) - 1, int(p / 100.0 * len(s)))]


def main(path):
    m = mavutil.mavlink_connection(path)
    t0 = None
    armed = []          # list of [t_arm, t_disarm]
    flying = []
    data = defaultdict(list)
    stak = defaultdict(lambda: 1e9)
    stak_total = {}
    esc_err = defaultdict(float)
    last_ekf = None     # (t, up)
    last_gps = None     # (t, alt, spd)
    gps_home = None
    baro_rows = []      # (t, baro, ekf_up, gps_alt, gps_spd)
    while True:
        r = m.recv_match(type=['EV', 'RPLD', 'PM', 'RTDT', 'DSF', 'ESC', 'RSSI',
                               'STAK', 'BAT', 'MCU', 'XKF1', 'GPS', 'BARO', 'VIBE'])
        if r is None:
            break
        if not hasattr(r, 'TimeUS'):
            continue
        t = r.TimeUS * 1e-6
        if t0 is None:
            t0 = t
        t -= t0
        k = r.get_type()
        if k == 'EV':
            if r.Id == 10:
                armed.append([t, None])
            elif r.Id == 11 and armed:
                armed[-1][1] = t
            elif r.Id == 28:   # NOT_LANDED
                flying.append([t, None])
            elif r.Id == 18 and flying and flying[-1][1] is None:
                flying[-1][1] = t
            continue
        data[k].append((t, r))
        if k == 'XKF1' and r.C == 0:
            last_ekf = (t, -r.PD)
        elif k == 'GPS' and r.I == 0 and r.Status >= 3:
            last_gps = (t, r.Alt, r.Spd)
        elif k == 'BARO' and r.I == 0 and last_ekf and last_gps:
            baro_rows.append((t, r.Alt, last_ekf[1], last_gps[1], last_gps[2]))

    def inside(t, spans):
        for a, b in spans:
            if t >= a and (b is None or t <= b):
                return True
        return False

    print(f"armed {[(round(a, 1), round(b or -1, 1)) for a, b in armed]}  "
          f"flying {[(round(a, 1), round(b or -1, 1)) for a, b in flying]}")

    def row(name, vals):
        if not vals:
            print(f"  {name:28s} -")
            return
        print(f"  {name:28s} mean {sum(vals)/len(vals):8.2f}  p50 {pct(vals, 50):8.2f}  "
              f"p95 {pct(vals, 95):8.2f}  max {max(vals):8.2f}  n={len(vals)}")

    for label, sel in (('disarmed', lambda t: not inside(t, armed)),
                       ('flying', lambda t: inside(t, flying))):
        print(f"\n[{label}]")
        row('RPLD.C0 %', [r.C0 for t, r in data['RPLD'] if sel(t)])
        row('RPLD.C1 %', [r.C1 for t, r in data['RPLD'] if sel(t)])
        row('RPLD.XHit %', [r.XHit for t, r in data['RPLD'] if sel(t)])
        row('PM.Load %', [r.Load * 0.1 for t, r in data['PM'] if sel(t) and t > 10])
        row('PM.NLon', [r.NLon for t, r in data['PM'] if sel(t) and t > 10])
        row('PM.MaxT us', [r.MaxT for t, r in data['PM'] if sel(t) and t > 10])
        row('PM.Mem B', [r.Mem for t, r in data['PM'] if sel(t) and t > 10])
        row('RTDT.dtMax ms', [r.dtMax * 1e3 for t, r in data['RTDT'] if sel(t)])
        row('RTDT.dtAvg us', [r.dtAvg * 1e6 for t, r in data['RTDT'] if sel(t)])
        row('RSSI.RXLQ', [r.RXLQ for t, r in data['RSSI'] if sel(t)])
        row('MCU.MTemp C', [r.MTemp for t, r in data['MCU'] if sel(t)])
        row('BAT.Volt', [r.Volt for t, r in data['BAT'] if sel(t)])
        row('BAT.Curr', [r.Curr for t, r in data['BAT'] if sel(t)])
        row('VIBE.VibeZ', [r.VibeZ for t, r in data['VIBE'] if sel(t)])

    dp = [(t, r.Dp) for t, r in data['DSF']]
    print(f"\nDSF.Dp at end {dp[-1][1] if dp else '-'}; "
          f"increments at {[round(t, 1) for (t, v), (t2, v2) in zip(dp, dp[1:]) if v2 > v][:10]}")
    print(f"BAT.CurrTot end {data['BAT'][-1][1].CurrTot:.0f} mAh" if data['BAT'] else '')
    clips = defaultdict(int)
    for t, r in data['VIBE']:
        clips[r.IMU] = max(clips[r.IMU], r.Clip)
    print(f"VIBE clips {dict(clips)}")

    for t, r in data['ESC']:
        if inside(t, armed):
            esc_err[r.Instance] = max(esc_err[r.Instance], r.Err)
    print(f"ESC.Err max per instance while armed {dict(esc_err)}")

    for t, r in data['STAK']:
        if t > 10:
            stak[r.Name] = min(stak[r.Name], r.Free)
            stak_total[r.Name] = r.Total
    print("STAK min free / total:")
    print("  " + ", ".join(f"{n} {stak[n]}/{stak_total[n]}" for n in sorted(stak)))

    # Baro against EKF (GPS height here) and GPS altitude in flight, by GPS speed band.
    # Each is taken relative to its own mean over the 5 s before arming.
    if armed and baro_rows:
        ta = armed[0][0]
        pre = [x for x in baro_rows if ta - 7 <= x[0] < ta]
        if pre:
            b0 = sum(x[1] for x in pre) / len(pre)
            e0 = sum(x[2] for x in pre) / len(pre)
            g0 = sum(x[3] for x in pre) / len(pre)
            print(f"\nBaro less EKF height in flight, by GPS ground speed (zeros from the 7 s before arming)")
            bands = [(0, 2), (2, 5), (5, 8), (8, 12), (12, 30)]
            for lo, hi in bands:
                d = [(x[1] - b0) - (x[2] - e0) for x in baro_rows
                     if inside(x[0], flying) and lo <= x[4] < hi]
                g = [(x[3] - g0) - (x[2] - e0) for x in baro_rows
                     if inside(x[0], flying) and lo <= x[4] < hi]
                if d:
                    print(f"  {lo:2d}-{hi:2d} m/s  baro-EKF mean {sum(d)/len(d):+6.2f}  p5 {pct(d, 5):+6.2f}  "
                          f"p95 {pct(d, 95):+6.2f} | GPS-EKF mean {sum(g)/len(g):+6.2f}  n={len(d)}")


if __name__ == '__main__':
    main(sys.argv[1])
