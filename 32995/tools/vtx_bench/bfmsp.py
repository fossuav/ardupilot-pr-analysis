"""Poll Betaflight MSP_VTX_CONFIG and MSP_DEBUG (run with Windows python.exe).

  python.exe bfmsp.py COM18 SECONDS
"""
import struct
import sys
import time

import serial

MSP_VTX_CONFIG = 88
MSP_DEBUG = 254


def request(s, cmd):
    s.write(b"$M<" + bytes([0, cmd, cmd]))
    t_end = time.time() + 1.0
    buf = b""
    while time.time() < t_end:
        buf += s.read(256)
        i = buf.find(b"$M>")
        if i >= 0 and len(buf) >= i + 5:
            size, rcmd = buf[i + 3], buf[i + 4]
            if len(buf) >= i + 6 + size:
                if rcmd == cmd:
                    return buf[i + 5:i + 5 + size]
                buf = buf[i + 6 + size:]
    return None


def main():
    s = serial.Serial(sys.argv[1], 115200, timeout=0.05)
    secs = float(sys.argv[2])
    t0 = time.time()
    last = None
    while time.time() - t0 < secs:
        v = request(s, MSP_VTX_CONFIG)
        d = request(s, MSP_DEBUG)
        line = "no reply"
        if v and len(v) >= 8:
            vtype, band, chan, power, pit = v[0], v[1], v[2], v[3], v[4]
            freq = struct.unpack_from("<H", v, 5)[0]
            ready = v[7]
            line = f"vtx type={vtype} band={band} ch={chan} power={power} pit={pit} freq={freq} ready={ready}"
        if d:
            n = len(d) // 2
            vals = struct.unpack_from("<%dh" % n, d)
            line += f" | debug {vals[:4]}"
        if line != last:
            print(f"{time.time() - t0:6.1f} {line}", flush=True)
            last = line
        time.sleep(0.5)


if __name__ == "__main__":
    main()
