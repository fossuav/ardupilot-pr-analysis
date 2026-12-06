#!/usr/bin/env python3
"""Capture the Pico 2's state after it has dropped off USB.

1. Start OpenOCD (no halt) and read, while the cores run: DHCSR, a few DWT_PCSR
   PC samples per core, the SCB fault registers, the watchdog (CTRL, REASON,
   SCRATCH) and the USB controller (MAIN_CTRL, SIE_CTRL, SIE_STATUS, address).
2. Halt both cores and take each core's registers and backtrace with GDB,
   plus Util's persistent data (scheduler task, internal errors).
OpenOCD is left running with the cores halted, for follow-up.

Usage: vanish_capture.py ELF OUTFILE
"""
import socket
import subprocess
import sys
import time

OOCD = "/opt/openocd-0.12.0+dev-x64-win"
elf, outpath = sys.argv[1], sys.argv[2]
out = open(outpath, "w")
SEP = b"\x1a"


def say(s):
    print(s, flush=True)
    out.write(s + "\n")
    out.flush()


def winpath(p):
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()


subprocess.Popen(["./openocd.exe", "-s", winpath(f"{OOCD}/scripts"), "-f", "interface/cmsis-dap.cfg",
                  "-f", "target/rp2350.cfg", "-c", "gdb port 50000", "-c", "tcl port 50001",
                  "-c", "telnet port 50002", "-c", "adapter speed 5000"],
                 cwd=OOCD, stdout=open(outpath + ".oocd.log", "w"), stderr=subprocess.STDOUT)
s = None
for _ in range(40):
    try:
        s = socket.create_connection(("127.0.0.1", 50001), timeout=15)
        break
    except OSError:
        time.sleep(0.5)
if s is None:
    sys.exit("no OpenOCD TCL port")


def tcl(cmd):
    s.sendall(cmd.encode() + SEP)
    buf = b""
    while not buf.endswith(SEP):
        chunk = s.recv(65536)
        if not chunk:
            break
        buf += chunk
    return buf[:-1].decode(errors="replace").strip()


def rd(core, addr, n=1):
    r = tcl(f"rp2350.cm{core} read_memory {addr:#x} 32 {n}")
    try:
        return [int(w, 16) for w in r.split()]
    except ValueError:
        return r


say(f"capture at {time.strftime('%Y-%m-%d %H:%M:%S')}")
for core in (0, 1):
    v = rd(core, 0xE000EDF0)
    if isinstance(v, list):
        d = v[0]
        say(f"core{core} DHCSR {d:#010x}: halted={(d >> 17) & 1} sleep={(d >> 18) & 1} lockup={(d >> 19) & 1} retire_st={(d >> 24) & 1} reset_st={(d >> 25) & 1}")
    else:
        say(f"core{core} DHCSR read failed: {v}")
    pcs = []
    for _ in range(8):
        p = rd(core, 0xE000101C)
        pcs.append(p[0] if isinstance(p, list) else p)
    say(f"core{core} DWT_PCSR samples: " + " ".join(f"{p:#010x}" if isinstance(p, int) else str(p) for p in pcs))
    regs = {"ICSR": 0xE000ED04, "SHCSR": 0xE000ED24, "CFSR": 0xE000ED28, "HFSR": 0xE000ED2C,
            "MMFAR": 0xE000ED34, "BFAR": 0xE000ED38}
    say(f"core{core} " + ", ".join(f"{k} {rd(core, a)[0]:#010x}" if isinstance(rd(core, a), list) else f"{k} ?" for k, a in regs.items()))
wd = rd(0, 0x400D8000, 11)
if isinstance(wd, list):
    c = wd[0]
    say(f"WATCHDOG CTRL {c:#010x}: enable={(c >> 30) & 1} pause_dbg0={(c >> 24) & 1} pause_dbg1={(c >> 25) & 1} time={c & 0xFFFFFF}; "
        f"REASON {wd[2]:#x}; SCRATCH " + " ".join(f"{x:#010x}" for x in wd[3:11]))
usb = rd(0, 0x50110000, 21)
if isinstance(usb, list):
    main, siectrl, siestat = usb[0x40 // 4], usb[0x4C // 4], usb[0x50 // 4]
    say(f"USB DEVADDRCTRL {usb[0]:#010x} (address {usb[0] & 0x7f}); MAIN_CTRL {main:#010x} controller_en={main & 1};"
        f" SIE_CTRL {siectrl:#010x} pullup_en={(siectrl >> 16) & 1}; SIE_STATUS {siestat:#010x} vbus={siestat & 1}"
        f" suspended={(siestat >> 4) & 1} connected={(siestat >> 16) & 1} line_state={(siestat >> 2) & 3}")
say(tcl("halt"))
time.sleep(0.5)
gdb = subprocess.run(["arm-none-eabi-gdb", "--nx", "-batch", elf,
                      "-ex", "set pagination off", "-ex", "target extended-remote :50000",
                      "-ex", "info threads", "-ex", "thread apply all info registers pc lr sp xpsr msp psp",
                      "-ex", "thread apply all bt 20",
                      "-ex", "p/x utilInstance.persistent_data",
                      "-ex", "p ch0.rlist.current->name", "-ex", "p ch1.rlist.current->name"],
                     capture_output=True, text=True, timeout=120)
say(gdb.stdout)
say(gdb.stderr[-3000:])
say("OpenOCD left running, cores halted")
