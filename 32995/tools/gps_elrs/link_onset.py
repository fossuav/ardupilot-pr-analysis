"""When the ELRS link starts, and the GPS before and after it."""
import sys
import statistics as st
from pymavlink import DFReader

for path in sys.argv[1:]:
    f = DFReader.DFReader_binary(path)
    link_t, texts, ubx2, gps, gpa = None, [], [], [], []
    while True:
        m = f.recv_msg()
        if m is None:
            break
        t = m.get_type()
        if t == "MSG":
            if any(k in m.Message for k in ("decoding CRSF", "Link rate", "Telemetry rate")):
                texts.append((m.TimeUS * 1e-6, m.Message))
                if link_t is None and "decoding CRSF" in m.Message:
                    link_t = m.TimeUS * 1e-6
        elif t == "UBX2":
            ubx2.append((m.TimeUS * 1e-6, (m.magI + m.magQ) / 2))
        elif t == "GPS":
            gps.append((m.TimeUS * 1e-6, m.Status, m.NSats))
        elif t == "GPA":
            gpa.append((m.TimeUS * 1e-6, m.HAcc))
    print(f"\n{path.split('/')[-1]}: link starts {link_t if link_t is None else round(link_t, 1)} s")
    for ts, s in texts[:4]:
        print(f"  {ts:7.1f} {s}")
    if link_t is None:
        continue
    pre = [x for t, x in ubx2 if t < link_t]
    post = [x for t, x in ubx2 if t > link_t + 5]
    print(f"  UBX2 mag before link: {['%.0f' % x for x in pre]}  after: median {st.median(post):.0f}, min {min(post):.0f}" if post else "")
    first_fix = next((t for t, s, n in gps if s >= 3), None)
    print(f"  first 3D fix {first_fix if first_fix is None else round(first_fix, 1)} s")
    for lo, hi, lab in ((0, link_t, "before link"), (link_t + 5, link_t + 60, "first minute after")):
        n = [n for t, s, n in gps if lo <= t < hi and s >= 3]
        h = [h for t, h in gpa if lo <= t < hi and h < 600]
        if n:
            print(f"  {lab}: NSats median {st.median(n):.0f}, HAcc median {st.median(h):.2f}")
