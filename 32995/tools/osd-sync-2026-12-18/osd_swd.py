#!/usr/bin/env python3
"""Watch the PIO OSD's sync input over SWD from boot (RPI_UAVFC, debug build 8346ad8e).

Run once the board is powered. Starts OpenOCD (bench tools ab.py), then for
SECONDS: each second samples GPIO23 (OSD_SYNC, behind the board's comparator)
as fast as SWD allows and reads AP_OSD_pico::vsync_count, the board's uptime
(TIMER0 TIMERAWL) and the PIO1 state machines' program counters. Halts nothing.
Releases OpenOCD at the end.

  osd_swd.py OUTDIR [SECONDS]
"""
import os
import socket
import sys
import time

sys.path.insert(0, "/home/andy/github/ardupilot-pr-analysis/32995/tools/plane_profile")
import ab   # noqa: E402
import tcl  # noqa: E402

VSYNC_COUNT = 0x20025790   # AP_OSD_pico::vsync_count in this build
SIO_GPIO_IN = 0xD0000004
TIMERAWL = 0x400B0028      # TIMER0, us since reset
PIO1 = 0x50300000
SYNC_PIN = 23


def main():
    out = sys.argv[1]
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 45
    os.makedirs(out, exist_ok=True)
    # wait for the board to be powered: retry OpenOCD until it examines the
    # target, so sampling starts within a second or two of power-on
    import subprocess
    wait_end = time.time() + 300
    s = None
    while time.time() < wait_end:
        p = subprocess.Popen(["./openocd.exe", "-s", ab.win(f"{ab.OOCD}/scripts"), "-f", "interface/cmsis-dap.cfg",
                              "-f", "target/rp2350.cfg", "-c", "gdb port 50000", "-c", "tcl port 50001",
                              "-c", "telnet port 50002", "-c", "adapter speed 5000"],
                             cwd=ab.OOCD, stdout=open(os.path.join(out, "openocd.log"), "w"), stderr=subprocess.STDOUT)
        t_try = time.time() + 3
        while time.time() < t_try and p.poll() is None:
            try:
                s = socket.create_connection(("127.0.0.1", 50001), timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        if s is not None:
            try:
                int(tcl.tcl(s, f"rp2350.cm0 read_memory {TIMERAWL:#x} 32 1").split()[0], 16)
                break
            except (ValueError, IndexError):
                s.close()
                s = None
        subprocess.run(["taskkill.exe", "/F", "/IM", "openocd.exe"], capture_output=True)
        time.sleep(0.5)
    if s is None:
        sys.exit("board never answered")
    print("connected", flush=True)

    def rd(addr, n=1):
        r = tcl.tcl(s, f"rp2350.cm0 read_memory {addr:#x} 32 {n}")
        return [int(w, 16) for w in r.split()]

    ctrl = rd(0x40028000 + 8 * SYNC_PIN + 4)[0]
    pad = rd(0x40038004 + 4 * SYNC_PIN)[0]
    print(f"GPIO{SYNC_PIN} CTRL {ctrl:#x} FUNCSEL {ctrl & 0x1f} PAD {pad:#x}", flush=True)
    print("uptime_s  samples  high%  edges  fields  pio1_pc", flush=True)
    t_end = time.time() + secs
    while time.time() < t_end:
        t1 = time.time() + 1.0
        n = high = edges = 0
        prev = None
        while time.time() < t1:
            v = (rd(SIO_GPIO_IN)[0] >> SYNC_PIN) & 1
            n += 1
            high += v
            if prev is not None and v != prev:
                edges += 1
            prev = v
        vs = rd(VSYNC_COUNT)[0]
        up = rd(TIMERAWL)[0] / 1e6
        pcs = [rd(PIO1 + 0x0D4 + 0x18 * sm)[0] for sm in range(4)]
        print(f"{up:8.1f} {n:8d} {100.0 * high / max(n, 1):6.1f} {edges:6d} {vs:7d}  {pcs}", flush=True)
    s.close()
    ab.release_openocd()


if __name__ == "__main__":
    main()
