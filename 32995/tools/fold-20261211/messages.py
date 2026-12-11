#!/usr/bin/env python3
"""Write messages.json: the edited messages of the commits that take folds."""
import json
import textwrap
import os
import subprocess

REPO = os.path.expanduser("~/github/ardupilot-rp2350")
HERE = os.path.dirname(os.path.abspath(__file__))
L = [x.strip() for x in open(os.path.join(HERE, "old.lst"))]


def orig(n):
    return subprocess.run(["git", "-C", REPO, "log", "-1", "--format=%B", L[n - 1]],
                          capture_output=True, text=True, check=True).stdout


def edit(n, *pairs):
    m = orig(n)
    for old, new in pairs:
        assert m.count(old) == 1, (n, old)
        m = m.replace(old, new)
    return m


M = {}

M[1] = """modules: update ChibiOS for RP2350 support

Moves modules/ChibiOS to the head of ArduPilot/ChibiOS#113, which adds
the RP2350 port. Its first commit backports chibios-upstream trunk at
c018723beb (2026-12-10) for the RP HAL, device headers, boards and
startup files: RP2350 startup and IMAGE_DEF, and RP drivers for ADC,
DMA, embedded flash, GPIO, I2C, PIO, PWM, SPI, timer, UART, USB and
watchdog. The ARMv8-M-ML-ALT kernel port with RP2 SMP support stays on
its March version, which RT 7.0.6 builds; trunk's later one needs RT 8.
The commits on top are ArduPilot's own: per-core SRAM idle loops, the
.ramtext copy before the PLL switch, XIP-safe scheduler and DMA
metadata, SPI start and abort handling, the refusal of a flash lockout
this port cannot provide, a fix to the March port's MPU context offset,
and the fix for chSysWaitSystemState() sampling the kernel state only
once, which hung core1 when it reached c1_main() before core0 had
finished chSysInit().

The boot sequence is chibios-upstream #793's: from flash only the flash
clock divider is raised, the core voltage is raised and left to settle
before the PLL switch, and the flash timing is written from RAM with
the QMI idle. A board sets the voltage with RP_VREG_MV, and a clock or
voltage above the rated one needs RP_ALLOW_OVERCLOCK. The boot flash can
run continuous read with a shorter deselect time
(RP_QMI_USE_CONTINUOUS_READ, RP_QMI_MIN_DESELECT_NS), off unless a
board defines them. An SMP build chooses with RP_EFL_XIP_SAFETY how a
flash write keeps the other core off XIP, and runs each core's idle
thread from its own SRAM loop only under CH_CFG_RP2350_SRAM_IDLE_LOOPS.

The changes outside the RP port are inert for STM32. hal_usb.h gains a
default USB_USE_EP0_THREAD FALSE that only the RP USB driver tests.
chinstances.c swaps in the per-core idle loops only under RP2350 with
SMP and CH_CFG_RP2350_SRAM_IDLE_LOOPS. chSysWaitSystemState() now reads
the state through a volatile pointer, and only the RP2350 core1 startup
calls it. hal_safety.h is trunk's. ArduPilot's STM32 builds use neither
mpu_v8m.h, the ARMv8-M-ML-ALT port nor ChibiOS's linker rules, where
rules_data.ld now bounds .ramtext. MatekH743 and MatekF405 Copter,
MatekF765-Wing Plane, MatekG474-Periph and MatekL431-Periph AP_Periph
and the CubeOrange bootloader are byte-identical.

No change to compiled output on STM32 boards.
"""

M[8] = edit(8, (
    "It\n  passes the toolchain prefix, so the script reads symbols with the\n"
    "  binutils that built them, and it is strict when the build includes\n"
    "  arducopter, whose registries are tuned.",
    "It\n  passes the toolchain prefix, so the script reads symbols with the\n"
    "  binutils that built them, and each program linked for hardware as\n"
    "  --program <name>:<vehicle directory>, so an entry marked with\n"
    "  programs, as [arduplane], is placed and checked only in those\n"
    "  programs' builds, from their own objects and library archives. It is\n"
    "  strict when the build includes arducopter, whose registries are\n"
    "  tuned."))

M[9] = edit(9, (
    "receive_time_constraint_us(). The transmit program has no parity bit, so\n"
    "a port asked for parity sends nothing rather than frames the far end\n"
    "would reject: SBUS output needs a hardware UART. ",
    "receive_time_constraint_us(). The transmit program has no parity bit, so\n"
    "a port asked for parity sends nothing rather than frames the far end\n"
    "would reject: SBUS output needs a hardware UART. A port takes the buffer\n"
    "floors UARTDriver gives a hardware UART, HAL_UART_MIN_RX_SIZE and\n"
    "HAL_UART_MIN_TX_SIZE, with receive scaled to the baud rate: MAVLink asks\n"
    "for 128 and 256 bytes, which no 266-byte MAVFTP reply fits. The two\n"
    "minimums move to UARTDriver.h so a board that overrides them sets both.\n"
    "Pins above GPIO31 are set through IOPORT2, which ChibiOS defines only on\n"
    "the RP2350B. "))

M[11] = edit(11, (
    "The generator resolves each \"(archive)\" entry",
    "An entry can name the programs it is for, as [arduplane] or\n"
    "[arducopter,arduplane]: it is placed, and a miss of it is fatal, only\n"
    "when --program names one of them, and given as\n"
    "<name>:<vehicle directory> its picks name those programs' own objects\n"
    "and lib<vehicle>_libs.a, which no other program links. A name that is\n"
    "not a vehicle program fails the build, so a misspelt [inlinable] is\n"
    "not taken for one. The list rides after an \"@\" in the condition\n"
    "field, so unmarked entries are unaffected.\n\n"
    "The generator resolves each \"(archive)\" entry"))

M[26] = edit(26, (
    "The common makefile builds the\nARMv8-M-ML-ALT SMP port and the core1 startup, and the SMP linker\nscript",
    "The common makefile builds the\nARMv8-M-ML-ALT SMP port and the core1 startup and selects ChibiOS's\n"
    "per-core SRAM idle loops, and the SMP linker\nscript"))

LOOP = ("\n\nCopter's main loop defaults to 200 Hz\n"
        "(AP_SCHEDULER_COPTER_DEFAULT_LOOP_RATE_HZ), as the rate loop runs on\n"
        "core1; other vehicles keep their own defaults.")
M[28] = edit(28, ("README covers setup.", "README covers setup." + LOOP))
M[29] = edit(29, ("HARDWARE.md has the pin\nassignments.", "HARDWARE.md has the pin\nassignments." + LOOP))

M[31] = edit(31, (
    "and prints registry lines for the hottest code still running\nfrom flash.",
    "and prints registry lines for the hottest code still running\n"
    "from flash. It reads each registry entry's name up to the \"#\", as the\n"
    "generator does, and counts a function as registered only if the\n"
    "profiled program places it."))

M[32] = edit(32, (
    "so the SRAM budget can be tracked.",
    "so the SRAM budget can be tracked. It keeps each entry's markers,\n"
    "program lists included, and leaves another program's entries as they\nare."))

M[59] = edit(59, (
    "It uses only git, waf and the cross binutils.",
    "An entry marked with programs is checked as waf checks it, with the\n"
    "program, strictly only for Copter; --verify skips entries for other\n"
    "programs, and what replaces a marked entry carries the same programs.\n\n"
    "It uses only git, waf and the cross binutils."))

M[55] = edit(55, (
    "The READMEs, hardware\nnotes and defaults.parm comments of all three boards describe the new\nclocks; no default changes.",
    "The READMEs, hardware\nnotes and hwdef comments of all three boards describe the new clocks;\n"
    "no default changes. Raspberry Pi has communicated privately that it has\n"
    "verified the RP2350 at 200 MHz and 1.15 V, with the flash at 100 MHz,\n"
    "across process, voltage and temperature; this is not published, and the\n"
    "published rating is still 150 MHz."))

M[58] = edit(58, (
    "how to measure a board's flash read window, and\nthe boot constraint on RXDELAY.",
    "how to measure a board's flash read window, and\n"
    "why the bootloader's flash timing has to read correctly at 200 MHz too.\n"
    "Say that Raspberry Pi's verification of 200 MHz and 1.15 V was\n"
    "communicated privately: it is not published, and the published rating\n"
    "is still 150 MHz."))

M[70] = edit(70, (
    "which applies to every\nvehicle. The RP2350 boards set 200 there because Copter's rate thread\n"
    "runs on the second core, and that put Plane, which has no rate thread,\nat four times its 50 Hz default.",
    "which applies to every\nvehicle. The RP2350 boards later in this series run Copter at 200 Hz,\n"
    "as its rate thread runs on the second core, and setting that there\n"
    "would put Plane, which has no rate thread, at four times its 50 Hz\ndefault."))

def rewrap(msg, start):
    paras = msg.split("\n\n")
    for i, p in enumerate(paras):
        if p.startswith(start):
            paras[i] = textwrap.fill(" ".join(p.split()), width=72, break_on_hyphens=False)
    return "\n\n".join(paras)


M[9] = rewrap(M[9], "PIOUART gives")
M = {k: v.rstrip() + "\n" for k, v in M.items()}
json.dump({str(k): v for k, v in M.items()}, open(os.path.join(HERE, "messages.json"), "w"), indent=1)
print("messages:", sorted(M))
