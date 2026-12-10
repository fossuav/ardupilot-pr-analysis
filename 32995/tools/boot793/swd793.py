#!/usr/bin/env python3
"""SWD checks of chibios-upstream #793's boot sequence on the COM15 RPI_UAVFC.

  swd793.py state                     VREG, QMI timing, PLL, measured clk_sys, cores, storage
  swd793.py xip BIN DIV/RXD...         halt both cores, read the app at 0x14020000 at each
                                       timing and compare with BIN, then watchdog reset
  swd793.py coldsim                   halt, VREG back to its 1.10 V reset value, watchdog reset
  swd793.py wdreset                   watchdog reset
OpenOCD is started for the command and released or shut down at its end.
"""
import os
import socket
import subprocess
import sys
import time

TOOLS = os.path.expanduser("~/github/ardupilot-pr-analysis/32995/tools/plane_profile")
sys.path.insert(0, TOOLS)
import ab  # noqa: E402
from tcl import tcl  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def windows_temp():
    """The Windows %TEMP% as OpenOCD and WSL see it: dump_image writes
    nothing to a \\wsl.localhost path."""
    w = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True,
                       text=True, cwd="/mnt/c").stdout.strip()
    lin = subprocess.run(["wslpath", "-u", w], capture_output=True, text=True).stdout.strip()
    return w.replace("\\", "/"), lin


WINTMP_W, WINTMP_L = windows_temp()
DHCSR, DCRSR, DCRDR, DEMCR = 0xE000EDF0, 0xE000EDF4, 0xE000EDF8, 0xE000EDFC
DWT_CTRL, DWT_CYCCNT, DWT_PCSR = 0xE0001000, 0xE0001004, 0xE000101C
POWMAN, QMI, PLL_SYS, CLOCKS, TIMER0 = 0x40100000, 0x400D0000, 0x40050000, 0x40010000, 0x400B0000
M0_TIMING = QMI + 0x0C
PSM_WDSEL_SET, WD_CTRL_SET = 0x4001A008, 0x400DA000
APP_NOCACHE = 0x14020000
STORAGE = (0x14010000, 0x14014000)   # uncached, 16 KB sectors (pages 16-19, 20-23)


class Swd:
    def __init__(self, tag):
        self.p = ab.start_openocd(os.path.join(HERE, f"openocd_{tag}.log"))
        self.s = socket.create_connection(("127.0.0.1", 50001), timeout=180)

    def cmd(self, c):
        return tcl(self.s, c)

    def rd(self, addr, n=1, core=0):
        r = self.cmd(f"rp2350.cm{core} read_memory {addr:#x} 32 {n}")
        try:
            return [int(w, 16) for w in r.split()]
        except ValueError:
            raise RuntimeError(f"read {addr:#x}: {r}")

    def wr(self, addr, val, core=0):
        return self.cmd(f"rp2350.cm{core} write_memory {addr:#x} 32 {{{val:#x}}}")

    def release(self):
        ab.release_openocd()

    def watchdog_reset(self):
        """Clear debug on both cores, select every PSM domain, trigger the watchdog."""
        self.cmd("poll off")
        for core in (0, 1):
            self.wr(DHCSR, 0xA05F0000, core)
        self.wr(PSM_WDSEL_SET, 0x01FFFFFF)
        try:
            self.wr(WD_CTRL_SET, 0x80000000)
        except OSError:
            pass
        time.sleep(0.5)
        try:
            self.s.sendall(b"shutdown\x1a")
        except OSError:
            pass
        for _ in range(40):
            if not ab.openocd_running():
                return
            time.sleep(0.5)
        print("WARNING: OpenOCD still running after shutdown")

    def halt_both(self):
        for core in (0, 1):
            self.cmd(f"rp2350.cm{core} arp_halt")
        for core in (0, 1):
            self.cmd(f"rp2350.cm{core} arp_waitstate halted 2000")
        return [(self.rd(DHCSR, 1, c)[0] >> 17) & 1 for c in (0, 1)]


def timing_str(t):
    return f"CLKDIV {t & 0xff} RXDELAY {(t >> 8) & 7} MIN_DESELECT {(t >> 12) & 0x1f} (raw {t:#010x})"


def state(sw):
    vctrl, vsts, vreg = sw.rd(POWMAN + 0x04, 3)
    vsel = (vreg >> 4) & 0x1f
    print(f"VREG {vreg:#06x}: VSEL {vsel:#04x} = {1100 + (vsel - 0x0b) * 50} mV, "
          f"UPDATE_IN_PROGRESS {(vreg >> 15) & 1}, HIZ {(vreg >> 1) & 1} | VREG_STS {vsts:#x} | VREG_CTRL {vctrl:#x}")
    print("M0_TIMING", timing_str(sw.rd(M0_TIMING)[0]))
    cs, pwr, fbdiv, prim = sw.rd(PLL_SYS, 4)
    pd1, pd2 = (prim >> 16) & 7, (prim >> 12) & 7
    print(f"PLL_SYS CS {cs:#x} (LOCK {cs >> 31}, REFDIV {cs & 0x3f}) FBDIV {fbdiv} POSTDIV {pd1}x{pd2}"
          f" -> {12 * fbdiv / max(1, cs & 0x3f) / max(1, pd1 * pd2):.1f} MHz from a 12 MHz XOSC")
    sysctrl, sysdiv, syssel = sw.rd(CLOCKS + 0x3C, 3)
    print(f"CLK_SYS CTRL {sysctrl:#x} DIV {sysdiv:#x} SELECTED {syssel:#x}")
    # clk_sys against the 1 MHz TIMER0, over about two seconds
    demcr = sw.rd(DEMCR)[0]
    dwt = sw.rd(DWT_CTRL)[0]
    if not (demcr >> 24) & 1 or not dwt & 1:
        print(f"  DWT CYCCNT off (DEMCR {demcr:#x} DWT_CTRL {dwt:#x}): enabling it to measure")
        sw.wr(DEMCR, demcr | (1 << 24))
        sw.wr(DWT_CTRL, sw.rd(DWT_CTRL)[0] | 1)
    c0, t0 = sw.rd(DWT_CYCCNT)[0], sw.rd(TIMER0 + 0x28)[0]
    time.sleep(2.0)
    c1, t1 = sw.rd(DWT_CYCCNT)[0], sw.rd(TIMER0 + 0x28)[0]
    print(f"measured clk_sys {((c1 - c0) & 0xffffffff) / ((t1 - t0) & 0xffffffff):.2f} MHz "
          f"over {((t1 - t0) & 0xffffffff) / 1e6:.2f} s")
    for core in (0, 1):
        dh = sw.rd(DHCSR, 1, core)[0]
        pcs = [sw.rd(DWT_PCSR, 1, core)[0] for _ in range(4)]
        print(f"core{core} DHCSR {dh:#010x} halted {(dh >> 17) & 1} lockup {(dh >> 19) & 1} "
              f"PCSR {' '.join(f'{p:#x}' for p in pcs)}")
    storage(sw)


def storage(sw):
    for i, base in enumerate(STORAGE):
        words = sw.rd(base, 4096)
        used = 4096
        while used and words[used - 1] == 0xFFFFFFFF:
            used -= 1
        print(f"storage sector {i} @{base:#x}: header {words[0]:#010x} {words[1]:#010x}, "
              f"{used * 4} of 16384 bytes written")


def xip(sw, binpath, timings):
    data = open(binpath, "rb").read()
    sw.cmd("targets rp2350.cm0")
    halted = sw.halt_both()
    print(f"both cores halted: {halted}")
    orig = sw.rd(M0_TIMING)[0]
    print("M0_TIMING before", timing_str(orig))
    results = []
    try:
        for div, rxd in timings:
            t = (orig & ~0x7ff) | (rxd << 8) | div
            sw.wr(M0_TIMING, t)
            got = sw.rd(M0_TIMING)[0]
            name = f"xip_{div}_{rxd}_{int(time.time())}.bin"
            t0 = time.time()
            r = sw.cmd(f'dump_image "{WINTMP_W}/{name}" {APP_NOCACHE:#x} {len(data)}')
            el = time.time() - t0
            path = f"{WINTMP_L}/{name}"
            dump = open(path, "rb").read() if os.path.exists(path) else b""
            bad = sum(1 for a, b in zip(dump, data) if a != b) + abs(len(dump) - len(data))
            first = next((i for i, (a, b) in enumerate(zip(dump, data)) if a != b), None)
            sample_ns = (div + rxd) * 2.5
            print(f"  CLKDIV {div} RXDELAY {rxd} (sample {sample_ns:.1f} ns at 200 MHz, M0_TIMING {got:#x}): "
                  f"{len(dump)} bytes in {el:.1f} s, {bad} bytes differ"
                  + (f", first at +{first:#x}" if first is not None else "") + (f" [{r}]" if r else ""))
            results.append((div, rxd, bad))
            if os.path.exists(path):
                os.remove(path)
    finally:
        sw.wr(M0_TIMING, orig)
        print("M0_TIMING restored", timing_str(sw.rd(M0_TIMING)[0]))
    return results


def main():
    op = sys.argv[1]
    sw = Swd(op)
    if op == "state":
        try:
            state(sw)
        finally:
            sw.release()
    elif op == "xip":
        timings = [tuple(int(x) for x in a.split("/")) for a in sys.argv[3:]]
        xip(sw, sys.argv[2], timings)
        sw.watchdog_reset()
        print("watchdog reset")
    elif op == "coldsim":
        sw.halt_both()
        vreg = sw.rd(POWMAN + 0x0C)[0]
        sw.wr(POWMAN + 0x2000 + 0x04, 0x5AFE0000 | (1 << 13))   # VREG_CTRL SET: UNLOCK
        sw.wr(POWMAN + 0x0C, 0x5AFE0000 | ((vreg & 0xffff & ~(0x1f << 4)) | (0x0b << 4)))
        v2 = sw.rd(POWMAN + 0x0C)[0]
        print(f"VREG {vreg:#06x} -> {v2:#06x} (VSEL {(v2 >> 4) & 0x1f:#04x})")
        sw.watchdog_reset()
        print("watchdog reset")
    elif op == "wdreset":
        sw.watchdog_reset()
        print("watchdog reset")
    else:
        sw.release()
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
