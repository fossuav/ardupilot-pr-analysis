"""Timeline of ELRS link, GPS and the u-blox signal magnitude, in 5 s bins."""
import sys
import statistics as st
from pymavlink import DFReader

for path in sys.argv[1:]:
    f = DFReader.DFReader_binary(path)
    rows = {"GPS": [], "GPA": [], "RSSI": [], "UBX2": [], "RCIN": [], "UBX1": []}
    texts = []
    while True:
        m = f.recv_msg()
        if m is None:
            break
        t = m.get_type()
        if t in rows:
            rows[t].append((m.TimeUS * 1e-6, m))
        elif t == "MSG":
            texts.append((m.TimeUS * 1e-6, m.Message))
    print(f"\n===== {path.split('/')[-1]}")
    for ts, s in texts:
        if any(k in s for k in ("CRSF", "ELRS", "RC Protocol", "RCInput", "GPS", "u-blox", "Radio", "EKF3 IMU0 is using GPS", "origin")):
            print(f"  {ts:7.1f} {s}")
    end = max(x[-1][0] for x in rows.values() if x)
    print("   t(s)  RSSIn  LQ%  RCINn  fix NSats  HAcc  VAcc  SAcc  UBX2 magI/magQ")
    for b in range(0, int(end) + 5, 5):
        sel = lambda k: [m for ts, m in rows[k] if b <= ts < b + 5]
        g, a, r, u, rc = sel("GPS"), sel("GPA"), sel("RSSI"), sel("UBX2"), sel("RCIN")
        if not (g or r or u):
            continue
        med = lambda xs: st.median(xs) if xs else float("nan")
        fix = max((m.Status for m in g), default=-1)
        acc = [m for m in a if m.HAcc < 600]
        ustr = " ".join(f"{m.magI}/{m.magQ}" for m in u)
        print(f"  {b:5d} {len(r):6d} {med([m.RXLQ for m in r]):4.0f} {len(rc):6d} {fix:4d} "
              f"{med([m.NSats for m in g]):5.0f} {med([m.HAcc for m in acc]):5.2f} "
              f"{med([m.VAcc for m in acc]):5.2f} {med([m.SAcc for m in acc]):5.2f}  {ustr}")
