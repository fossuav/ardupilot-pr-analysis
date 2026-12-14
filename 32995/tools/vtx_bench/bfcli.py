"""Betaflight CLI over a COM port (run with Windows python.exe).

  python.exe bfcli.py COM18 "cmd1" "cmd2" ...

Enters the CLI with '#', runs each command and prints its output. A final
"save" reboots the board; otherwise the CLI is left with "exit" only when
asked, since exit also reboots.
"""
import sys
import time

import serial


def read_until_quiet(s, quiet=0.6, limit=15.0):
    buf = b""
    t_end = time.time() + limit
    last = time.time()
    while time.time() < t_end:
        chunk = s.read(4096)
        if chunk:
            buf += chunk
            last = time.time()
        elif time.time() - last > quiet and buf:
            break
    return buf.decode(errors="replace")


def main():
    port = sys.argv[1]
    s = serial.Serial(port, 115200, timeout=0.05)
    s.reset_input_buffer()
    s.write(b"#\r\n")
    print(read_until_quiet(s, limit=5).strip())
    for cmd in sys.argv[2:]:
        s.write(cmd.encode() + b"\r\n")
        quiet = 2.0 if cmd.startswith(("save", "exit")) else 0.6
        print(f"===== {cmd}")
        print(read_until_quiet(s, quiet=quiet).replace("\r", "").strip())
    s.close()


if __name__ == "__main__":
    main()
