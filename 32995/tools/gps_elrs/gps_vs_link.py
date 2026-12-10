"""Per log: GPS quality while the ELRS link is up vs down, with a fix."""
import sys
import statistics as st
from pymavlink import DFReader

def load(path):
    f = DFReader.DFReader_binary(path)
    gps, gpa, rssi, ubx2, armed = [], [], [], [], []
    while True:
        m = f.recv_msg()
        if m is None:
            break
        t = m.get_type()
        if t == "GPS":
            gps.append((m.TimeUS * 1e-6, m.Status, m.NSats, m.HDop))
        elif t == "GPA":
            gpa.append((m.TimeUS * 1e-6, m.HAcc, m.VAcc, m.SAcc))
        elif t == "RSSI":
            rssi.append((m.TimeUS * 1e-6, m.RXLQ))
        elif t == "UBX2":
            ubx2.append((m.TimeUS * 1e-6, (m.magI + m.magQ) / 2))
        elif t == "EV" and m.Id in (10, 11):
            armed.append((m.TimeUS * 1e-6, m.Id))
    return gps, gpa, rssi, ubx2, armed

def lq_at(rssi, t):
    # last RSSI sample at or before t
    lo, hi = 0, len(rssi) - 1
    if not rssi or rssi[0][0] > t:
        return None
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if rssi[mid][0] <= t:
            lo = mid
        else:
            hi = mid - 1
    return rssi[lo][1] if t - rssi[lo][0] < 1.0 else 0  # no RSSI for 1 s: link down

for path in sys.argv[1:]:
    gps, gpa, rssi, ubx2, armed = load(path)
    first_fix = next((t for t, s, n, h in gps if s >= 3), None)
    print(f"\n{path.split('/')[-1]}: log {gps[0][0]:.0f}-{gps[-1][0]:.0f} s, first 3D fix at "
          f"{first_fix if first_fix is None else round(first_fix)} s, arm/disarm {[(round(t), i) for t, i in armed]}")
    down = [(t, lq) for t, lq in rssi if lq == 0]
    print(f"  RSSI samples {len(rssi)}, LQ==0 samples {len(down)}"
          + (f" from {down[0][0]:.0f} to {down[-1][0]:.0f} s" if down else ""))
    for label, want_up in (("link up  ", True), ("link down", False)):
        g = [(n, h) for t, s, n, h in gps if s >= 3 and ((lq_at(rssi, t) or 0) > 0) == want_up]
        a = [(ha, va, sa) for t, ha, va, sa in gpa if ha < 600 and ((lq_at(rssi, t) or 0) > 0) == want_up]
        u = [mg for t, mg in ubx2 if ((lq_at(rssi, t) or 0) > 0) == want_up]
        if not g:
            print(f"  {label}: no fixed GPS samples")
            continue
        print(f"  {label}: {len(g)} fixed samples, NSats median {st.median(n for n, h in g):.0f}"
              f" (min {min(n for n, h in g)}), HDop {st.median(h for n, h in g):.2f},"
              f" HAcc {st.median(x[0] for x in a):.2f} VAcc {st.median(x[1] for x in a):.2f}"
              f" SAcc {st.median(x[2] for x in a):.2f}, UBX2 mag {st.median(u) if u else float('nan'):.0f}")
