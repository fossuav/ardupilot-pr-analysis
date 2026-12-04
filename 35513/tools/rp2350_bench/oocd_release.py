#!/usr/bin/env python3
"""Release OpenOCD from the running RP2350 before any reboot or upload:
stop polling, clear C_DEBUGEN on both cores (else a later fault halts at a
bkpt instead of resetting through the watchdog), then shut OpenOCD down.
"""
import socket

SEP = b"\x1a"
s = socket.create_connection(("127.0.0.1", 50001), timeout=10)


def tcl(cmd):
    s.sendall(cmd.encode() + SEP)
    buf = b""
    while not buf.endswith(SEP):
        buf += s.recv(65536)
    return buf[:-1].decode(errors="replace").strip()


print("cm0", tcl("rp2350.cm0 curstate"), "cm1", tcl("rp2350.cm1 curstate"))
tcl("poll off")
for core in ("cm0", "cm1"):
    tcl(f"rp2350.{core} write_memory 0xE000EDF0 32 0xA05F0000")
    print(core, "DHCSR", tcl(f"rp2350.{core} read_memory 0xE000EDF0 32 1"))
try:
    tcl("shutdown")
except (ConnectionError, OSError):
    pass
print("openocd shut down")
