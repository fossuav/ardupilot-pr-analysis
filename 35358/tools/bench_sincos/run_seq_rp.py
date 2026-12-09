#!/usr/bin/env python3
"""Run the #35358 sincosf A/B on one bench board: flash, arm, measure, in alternating boots.

usage: run_seq.py h7|rp SEQUENCE        e.g. run_seq.py h7 ASHHSAASHHSA
       run_seq.py h7|rp flash APJ       flash one image (the restore)

h7: TBS_LUCID_H7 on COM29 (bootloader COM27); the session measures load from @SYS/threads.txt windows.
rp: RPI_UAVFC on COM15; both cores' PCs sampled over SWD (picoprobe) without halting, as on 2026-11-23.
"""
import os
import re
import socket
import subprocess
import sys
import time

SP = "/tmp/claude-1000/s/864656940489/scratchpad/sincos-ab"
WD = "/mnt/c/Users/Andy/AppData/Local/Temp/sincos-ab"
WD_WIN = r"C:\Users\Andy\AppData\Local\Temp\sincos-ab"
REPO = "/home/andy/github/ardupilot-rp2350"
OOCD = "/opt/openocd-0.12.0+dev-x64-win"
SEP = b"\x1a"
DHCSR = 0xE000EDF0
SETTLE_S = 14
SAMPLES = {1: 40000, 0: 25000}

KIND = sys.argv[1]
BOARD, PORT, UPLOAD_PORTS = {"h7": ("TBS_LUCID_H7", "COM29", "COM29,COM27"),
                             "rp": ("RPI_UAVFC", "COM15", "COM15")}[KIND]
DATA, DATA_WIN = f"{WD}/{KIND}", f"{WD_WIN}\\{KIND}"
ENV = dict(os.environ, BENCH_PORT=PORT, BENCH_KIND=KIND, BENCH_DIR=DATA_WIN, WSLENV="BENCH_PORT:BENCH_KIND:BENCH_DIR")


def win(p):
    return subprocess.check_output(["wslpath", "-w", p], text=True).strip()


def say(*a):
    print(*a, flush=True)


def flash(apj, log):
    for attempt in (1, 2):
        r = subprocess.run(["timeout", "300", "python.exe", win(f"{REPO}/Tools/scripts/uploader.py"), "--port",
                            UPLOAD_PORTS, win(apj)], stdout=open(log, "wb"), stderr=subprocess.STDOUT)
        if r.returncode == 0:
            return
        say(f"  upload attempt {attempt} failed, see {log}")
        time.sleep(5)
    sys.exit("upload failed twice")


def tcl(sock, cmd):
    sock.sendall(cmd.encode() + SEP)
    buf = b""
    while not buf.endswith(SEP):
        chunk = sock.recv(65536)
        if not chunk:
            break
        buf += chunk
    return buf[:-1].decode(errors="replace").strip()


def sample_rp(run_id):
    # the picoprobe sometimes fails its USB product-string read; OpenOCD then finds no CMSIS-DAP device
    for attempt in (1, 2, 3):
        try:
            return sample_rp_once(run_id, attempt)
        except RuntimeError as e:
            if "TCL port" not in str(e) or attempt == 3:
                raise
            say(f"  OpenOCD attempt {attempt} failed, retrying")
            subprocess.run(["taskkill.exe", "/IM", "openocd.exe", "/F"], capture_output=True)
            time.sleep(5)


def sample_rp_once(run_id, attempt):
    outdir = f"{DATA}/{run_id}"
    logf = open(f"{outdir}/openocd{attempt}.log", "w")
    proc = subprocess.Popen(["./openocd.exe", "-s", win(f"{OOCD}/scripts"), "-f", "interface/cmsis-dap.cfg",
                             "-f", "target/rp2350.cfg", "-c", "gdb port 50000", "-c", "tcl port 50001",
                             "-c", "telnet port 50002", "-c", "adapter speed 5000"],
                            cwd=OOCD, stdout=logf, stderr=subprocess.STDOUT)
    sock = None
    try:
        deadline = time.time() + 15
        while time.time() < deadline and proc.poll() is None:
            try:
                sock = socket.create_connection(("127.0.0.1", 50001), timeout=5)
                break
            except OSError:
                time.sleep(0.2)
        if sock is None:
            raise RuntimeError("OpenOCD did not open its TCL port")
        sock.settimeout(15)
        time.sleep(0.5)
        for core in (0, 1):
            v = int(tcl(sock, f"rp2350.cm{core} read_memory {DHCSR:#x} 32 1").split()[0], 16)
            if (v >> 17) & 1 or (v >> 19) & 1:
                raise RuntimeError(f"core{core} halted or locked up: DHCSR {v:#x}")
        for core, n in SAMPLES.items():
            out = subprocess.run(["python.exe", "-u", f"{WD_WIN}\\pcs.py", str(core), str(n),
                                  f"{DATA_WIN}\\{run_id}\\pcsr{core}.txt"], capture_output=True, text=True, timeout=180)
            say("  " + out.stdout.strip().split("->")[0])
    finally:
        if sock is not None:
            tcl(sock, "poll off")
            for core in (0, 1):
                tcl(sock, f"rp2350.cm{core} write_memory {DHCSR:#x} 32 {{0xA05F0000}}")
            try:
                sock.sendall(b"shutdown" + SEP)
            except OSError:
                pass
            sock.close()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill.exe", "/IM", "openocd.exe", "/F"], capture_output=True)
            say("  OpenOCD had to be killed")
        logf.close()


def elf_hash(tag):
    text = subprocess.check_output(["strings", "-a", f"{SP}/fw/{BOARD}/{tag}/arducopter.elf"], text=True,
                                   errors="replace")
    return re.search(r"ArduCopter V4\.8\.0-[\w-]+ \(([0-9a-f]{8})\)", text).group(1)


def run_sequence(sequence):
    hashes = {t: elf_hash(t) for t in sorted(set(sequence))}
    say("builds:", hashes)
    for i, tag in enumerate(sequence):
        run_id = f"run{i + 1:02d}{tag}"
        outdir = f"{DATA}/{run_id}"
        os.makedirs(outdir, exist_ok=True)
        say(f"=== {run_id}: {hashes[tag]} at {time.strftime('%H:%M:%S')}")
        flash(f"{SP}/fw/{BOARD}/{tag}/arducopter.apj", f"{outdir}/upload.log")
        p = subprocess.Popen(["timeout", "600", "python.exe", "-u", f"{WD_WIN}\\bench_session.py", "run", run_id,
                              hashes[tag]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=ENV)
        armed = False
        try:
            for line in p.stdout:
                line = line.strip()
                if "WARNING" not in line:
                    say("  " + line)
                if line == "ARMED" and not armed:
                    armed = True
                    if KIND == "rp":
                        time.sleep(SETTLE_S)
                        try:
                            sample_rp(run_id)
                        finally:
                            open(f"{DATA}/sampling_done", "w").close()
        finally:
            p.wait()
        if p.returncode != 0 or not armed:
            sys.exit(f"{run_id} failed, session exit {p.returncode}")
    say("sequence done")


if __name__ == "__main__":
    if sys.argv[2] == "flash":
        os.makedirs(f"{DATA}/flash", exist_ok=True)
        flash(sys.argv[3], f"{DATA}/flash/upload_{os.path.basename(sys.argv[3])}.log")
        say("flashed", sys.argv[3])
    else:
        run_sequence(sys.argv[2])
