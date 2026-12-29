# RP2350 bench and fleet

How the boards on Andy's bench and in the air are set up, what each last
ran, and how to work with them without breaking anything. Dated results are
in the `bench-YYYY-MM-DD.md` files here and in `Tools/RP2350/HISTORY.md` on
the alpha branch of fossuav/ardupilot-rp2350. Moved here from per-machine
notes on 2026-12-13.

## Before touching a board

- COM ports move: the wing was COM32, the bench quad COM15, the flight quad
  COM17, the Pico 2 COM16. List them with PowerShell `Get-PnpDevice` first.
- Another session may be using a board: check for `openocd*` and
  `bridge.py` processes, and ask before flashing a board that is not the one
  expected. Two bridges on one port look like a dead board, with no
  HEARTBEAT at all.
- Never `pkill -f openocd` from a shell whose own command line names
  openocd: it kills itself.
- Never save or restore a board's settings with a binary flash dump (Andy,
  2026-12-14): back up the parameters over MAVLink (`ident.py` writes
  `params.txt`) and put them back over MAVLink, one `PARAM_SET` each
  (`param_restore.py FILE [--dry-run]`; run it again after a reboot for
  parameters an enable or a script adds).
  Writing a dump back over SWD restores far more than the parameters, and
  too much can go wrong. On 2026-12-14 COM15 lost its IMU in both
  ArduPilot and Betaflight after its storage was restored that way, and
  came back only when Andy reflashed stock firmware, losing its settings.
  A flash dump is for recovering firmware nobody kept (see Procedures),
  never for settings.

## Tools

In `tools/`:

- `scripting_profile/bridge.py COMn 127.0.0.1 5770` bridges a board's USB
  serial to a pymavlink `tcpin:0.0.0.0:5770`. Stop it before uploading.
- `plane_profile/ident.py OUTDIR` reads the version and every parameter:
  back up before flashing.
- `plane_profile/ab.py` has `stop_bridge()` and the OpenOCD launcher: the
  Windows build at `/opt/openocd-0.12.0+dev-x64-win`, the CMSIS-DAP
  picoprobe, TCL on port 50001. `rp2350.cm0 read_memory ADDR 32 N` reads
  while the cores run. `plane_profile/tcl.py` has `dhcsr` and `release`.
- `boot793/` (2026-12-10, chibios-upstream #793): `swd793.py` reads the
  boot state (VREG, QMI timing, PLL, clk_sys measured by DWT CYCCNT against
  TIMER0, the storage sector headers); `xip` halts both cores and reads the
  app back at 0x14020000 at each CLKDIV/RXDELAY; `coldsim` writes POWMAN
  VREG back to 1.10 V then watchdog-resets, a stand-in for a power-on;
  `wdreset`. `bootloop.py` reboots over MAVLink, `coldwatch.py` logs every
  boot while someone power-cycles, `flood.py` saves parameters (about 800
  force a storage sector switch, and the next boot erases the full sector).
- `pico2_bench/`: `soak.py` (closed-port reboot soaks) and
  `vanish_capture.py` (for a board that drops off USB).
- `../35513/tools/mav.py` takes `MAV_PORT` for any bridge port.

## Boards

**Bench RPI_UAVFC (COM15), 2026-12-29:** on test build `9312be5f`, #32995's
`e2e161c7eb` less its UART start-up commit, same parameters as before
([bench-2026-12-29.md](bench-2026-12-29.md)). A GPS is on SERIAL2.

**Bench RPI_UAVFC (COM15), 2026-12-24:** on the PR's `0e359ec7` with the
rebuilt bootloader, and ESCs (no motors), an analog camera and a VTX
attached. `SERVO_BLH_AUTO` 1, `MOT_PWM_TYPE` 6, `SERVO_BLH_BDMASK` 15 and
`SERVO_DSHOT_ESC` 3 are set for the flight test, all 0 before. It needs its
accelerometer and compass calibrated ([bench-2026-12-24.md](bench-2026-12-24.md)).
Setup, from earlier:

**Bench RPI_UAVFC (COM15).** PIO OSD (`OSD_TYPE` 6), which owns PIO1, so no
NeoPixel output can start; `NTF_LED_TYPES` 123079 has no NeoPixel bit
either (add 256 for a test). Plain PWM motors (`MOT_PWM_TYPE` 0), no
receiver or GPS. The picoprobe has been on it since 2026-12-07, with the
PR-built bootloader from `f328fe4ca2` (fast GET_CRC). Its flash before
that (first 1.5 MB) and its parameters are backed up, untracked, in
`data/com15-backup/` on the bench PC. On 2026-12-08 it ran the
Simulation-on-Hardware build `2aa867de` (`RPI_UAVFC-SimOnHW`, branch
`sih-autoacro`), whose parameters are the simulator's: the compass
priorities name the sim compasses, `GPS1_TYPE` 100, `BATT_MONITOR` 0. A
real RPI_UAVFC build then refuses even a forced arm ("EKF3 Roll/Pitch
inconsistent"): set `COMPASS_PRIO1_ID` 855305, `GPS1_TYPE` 1 and
`BATT_MONITOR` 4 for hardware tests, then restore
(`data/com15-backup/params-2026-12-07-before-sih.txt`). Its card holds
`LED_roll.lua` and `autoacro.lua`. At the end of 2026-12-10 it ran alpha3
`f45d099a` (ChibiOS `620370d9`), whose RPI_UAVFC Copter code is
byte-identical to the published `807e52d4`. Since 2026-12-13 it runs
#32995's `0ed0a32d` (ChibiOS `6809535e`), which has no flash images, so
`autoacro.lua` fails to load for lack of memory and its `AUTA_*`
parameters are absent. Its parameters on alpha3 are in
`data/com15-backup/params-2026-12-13-before-0ed0a32d.txt` (untracked).
On 2026-12-14 it was used for SmartAudio tests of #35191 and #35670,
lost its IMU (above), and Andy reflashed alpha3 `ffcb473c`, which wiped
its settings (the wiped set is `params-2026-12-14-alpha3-stock-before-restore.txt`).
The 2026-12-13 file was then put back over MAVLink: all 1239 parameters
match it but the six rewritten at each boot (`BARO1_GND_PRESS`,
`COMPASS_EXTERNAL`, `INS_GYR1_CALTEMP`, `INS_GYROFFS_*`). Device IDs were
not restored, so `COMPASS_PRIO1_ID` is the real compass's 855305; the file's
simulator-era `GPS1_TYPE` 100 and `BATT_MONITOR` 0, and `FS_THR_ENABLE` 0,
are back as they were. SmartAudio is off again (`SERIAL4_PROTOCOL` -1,
`VTX_ENABLE` 0). `params-2026-12-14-before-vtx.txt` (on `0ed0a32d`,
untracked) is the set read before the day's tests. Its
analog SmartAudio v2 VTX is on SERIAL4 (VID connector, GPIO16) with an
antenna. SmartAudio on SERIAL4 needs `VTX_OPTIONS` bit 4 (16, the leading
zero byte): without it the VTX never answers, as the line rests low on
the pull-down and the first start bit is lost. Betaflight always sends
the zero byte on RP2350. The 2026-10-28 runs used `VTX_OPTIONS` 17.
The 2026-12-14 runs and the IMU incident are in
[bench-2026-12-14.md](bench-2026-12-14.md); after them the board was back
on alpha3 with the restored parameters.
Since 2026-12-15 it runs the alpha3 restack on the rebased #32995
(`ec8e06d2`, the firmware of alpha3 as pushed at `c2f0e9d2ed`, whose two
commits on top are records; Tools/RP2350/HISTORY.md, 2026-12-15) with the
same parameters, read first into `params-2026-12-15-before-restack.txt`.
The 4 MB flash dumps of 2026-12-14 in `data/com15-backup/` are not to be
used for settings (see "Before touching a board").
The bridge was left stopped.
On the bench without GPS, EKF3 predicts at 100 Hz with stateIndexLim 21
(compass states on) and force-resets about every 12 s.

On 2026-12-22 it was found on `alpha3-auto-acro` `8346ad8e` with the debug
report on and 1246 parameters (`data/2026-12-22-com15/params-full.txt`,
untracked), and now runs the rebased alpha3 `8d8a2de7` with the same
parameters.

**Pico 2 (COM16, board 7181).** A stock Pico 2, flash Winbond W25Q32JV. The
picoprobe was wired to it on 2026-12-06 (OpenOCD attaches without halting)
and moved to COM15 on 2026-12-07. It runs alpha2 `ee17c32c` plus the USB
fix's third version (the content of `c3e47d5798`), reporting `ee17c32c`.
Its bootloader was replaced over SWD on 2026-12-06 with the committed
`Pico2_bl.bin` (the old 32 KB region, which differed from offset 0x40, is in
`data/pico2-backup/`, untracked). The app cannot reflash its bootloader
(`AP_BOOTLOADER_FLASHING_ENABLED` 0): use SWD (`flash write_image erase` at
0x10000000, then a power cycle) or BOOTSEL and the UF2. It dropped off USB
twice on 2026-12-05; after a replug and the probe wiring, two 60-cycle
closed-port soaks came back 120 of 120 (`STAT_BOOTCNT` 179).

**Flight quad (COM17 on USB).** Andy's iFlight 5 inch, RPI_UAVFC board
`99F517D8` (a modified R3), MSP DisplayPort (`OSD_TYPE` 5), NeoPixels on
outputs 5, 6 and 8. It is not the COM15 bench quad: a script or setting put
on the bench board is not on its card. Compass 1 has been an IST8310 (dev
id 658953) on `COMPASS_ORIENT` 101 since before 2026-11-23. Its u-blox M10
is swamped by the ELRS receiver's telemetry, whose antenna was an inch
away (HISTORY.md, 2026-12-09); `UBX2` magI/magQ read about 130-145 with the
transmitter off and 183-255 with it on, the quick check after any change,
and every "GPS Glitch or Compass error" has been the speed accuracy this
degrades. Logs 31 and 32 of 2026-12-11 flew with `EK3_VEL_I_GATE` 1000 and
`FS_EKF_THRESH` 1.1, field-test values to return to 500 and 0.8. It kept
the committed October bootloader, on which Mission Planner's `GET_CRC` (4.6
s) outlasts its ~1.5 s wait, until Andy put the new one on by BOOTSEL.

**Flight wing "Chupito" (COM32, board 81104608).** Plane, no compass, no
airspeed. It flew alpha2 `8d7e3988` on 2026-12-05 with `SCHED_LOOP_RATE`
200 (50 on `a600ccc8` in November), OneShot elevons on outputs 3 and 5 and a
CRSF Lua menu; its November parameters are in
`data/2026-11-27-flight-board/before/`. Its TAKEOFF launches are held at
75-86 deg nose-up; one crashed on 2026-12-05 (log 48), when Plane's pitch
controller took its "inverted" branch on the Euler roll near vertical and
reset its input shaper to -170 deg/s, overshooting to -67 deg (#35564,
#35565). Plane's EKF3 does not start without a 3D fix, so indoors it shows
"EKF3 Roll/Pitch inconsistent" against DCM.

**RPI_UAVFC R4 (COM63, board 7180).** From Raspberry Pi, 2026-12-21: no SWD
header, and the boot flash is a Puya PY25Q32HB, whose QE bit is clear as
shipped, so XIP ran on BBh dual I/O until a test build set QE; it now runs
EBh quad with any firmware (`bench-2026-12-21-r4.md`). On alpha3
`d91d00cb`. Nothing attached. Without SWD it recovers over USB only: the bootloader waits 1 s
at power-on, and stays up after a watchdog within 30 s of boot. Bridge on
port 5793 here. Parameters at arrival: `data/2026-12-21-r4/`. By 2026-12-22
Andy had put a flight setup on it (the flight quad's compass ID, X_REV,
DShot600, fence, AutoAcro's parameters) on alpha3 `2966c936`: ask before
flashing it. All 1466 parameters are in `data/2026-12-22-r4/`, untracked. The same day it went into the flight quad,
on `alpha3-auto-acro` `a86e4919`. Its current input, disarmed on a flight
battery, sits at 1.3 mV at a die temperature of 28.9 C and 1.6 mV at 35 C,
where the R3's zero was 47-67 mV and moved 1.7-2.9 mV/C, so
`BATT_AMP_OFFSET` is now 0.0015 and `BATT_AMP_PERVLT` stays 295. That is
close to the ADC's 0 V floor, so a small negative offset would not show, and
the scale has not been checked in flight. The IST8310 is in slot 1, whose
`COMPASS_MOT` (-6.31, -1.87, 6.60) is the refit of 2026-12-08; slot 2 holds
the superseded one of 2026-10-30. The compass needs calibrating on this
board.

**Picoprobe (COM10, CMSIS-DAP 2e8a:000c).** It can get stuck: OpenOCD logs
"could not read product string ... Pipe error" and finds no CMSIS-DAP
device, though Windows still lists it. Replug it (2026-12-08).

## Procedures

- Upload with Windows `python.exe Tools/scripts/uploader.py`. It sometimes
  stops partway with "timeout waiting for data"; the bootloader stays up
  and a retry works.
- Mission Planner's firmware page probes any board that enumerates, and a
  probed ArduPilot bootloader waits forever: a board can sit in its
  bootloader, with no heartbeat and host writes timing out, until someone
  reboots it.
- A board stuck in the bootloader after a reset: read watchdog SCRATCH[4]
  (timeout) and SCRATCH[5] (0xB0011000 in `bootloader()`; 0xB0010007 held
  after a watchdog within 30 s of the app's boot, before it set
  RTC_BOOT_FWOK). On 2026-12-10 one sat in `bootloader(3000)` past its
  timeout with Mission Planner running, so a host had synced. Recover
  without a reset by sending `21 20` (GET_SYNC) then `30 20` (BOOT)
  through the bridge; both answer `12 10`.
  **Corrected 2026-12-25:** the hold after a watchdog within 30 s, here and in
  the R4's entry above, is not in the RP2350 bootloaders. That code in
  `AP_Bootloader.cpp` is built only for boards with CAN (read from the source
  at `929798d38f`). On 2026-12-24 a watchdog reset on COM15 went straight to
  the app, so without SWD the 1 s wait at power-on is the way in.
- Release OpenOCD (`poll off`, clear DHCSR C_DEBUGEN, `shutdown`) before
  any reboot.
- An OpenOCD `reset run` can leave core1 in the boot ROM (PCSR 0x19c,
  sleeping) while `c1_xip_lock_ready` is 1; every flash operation then
  waits on core1's park handshake and the main loop starves ("Storage:
  failed at 0:4" on the console, no MAVLink). Recover without a power
  cycle, in the OpenOCD TCL: `poll off`, clear DHCSR on both cores
  (`mww 0xE000EDF0 0xA05F0000`), set PSM WDSEL (`mww 0x4001a008
  0x01ffffff`), trigger the watchdog (`mww 0x400da000 0x80000000`), shut
  down. Check core1's DWT PCSR (0xE000101C) is in RAM or XIP before testing
  anything that writes flash.
- Restoring a firmware nobody kept: read the app back over SWD with OpenOCD
  `dump_image` from 0x10020000 (the app at 128 KB) while the cores run,
  then wrap it as an `.apj` (header from any RPI_UAVFC `.apj`, image
  trimmed at the trailing 0xFF). `dump_image` silently writes nothing to a
  `\\wsl.localhost` path: write to the Windows `%TEMP%` and move it. Done on
  2026-12-04 for the Lua-image build `72047fff` (copy in `../35550/`).
  Readbacks include the `LUIM` Lua image store past the code, which the
  firmware rewrites at boot.
- Armed tests with no receiver: with `FS_THR_ENABLE` 1 the radio failsafe
  disarms 0.03 s after the arm ACK, so an "armed" test is really disarmed.
  Set it to 0, restore 1 afterwards, and count HEARTBEAT armed bits through
  the window. Check the battery voltage first: USB alone reads about 0.4 V
  and leaves the ESCs unpowered.
- Pin functions, read over SWD while running: IO_BANK0 GPIOn_CTRL at
  0x40028000 + 8n + 4, FUNCSEL bits 4:0 (4 PWM, 6/7/8 PIO0/1/2); PIO CTRL
  SM_ENABLE at 0x50200000, 0x50300000 and 0x50400000.
- MAVFTP get, put and remove work, but `ListDirectory` failed for every
  directory through the pymavlink helper (not chased). `@SYS/flash.bin`
  reports 100000 bytes, the `@SYS` placeholder size, so pymavlink stops
  there: override `requested_size` after the open to read more (1.3 MB took
  44 s on COM16).
- Before `ca60a620ea`, a build booted with nobody reading its USB port for
  the first ~10 s latched internal error 0x8000 `main_loop_stk`, which
  blocks arming until a reboot: after an upload, or a reboot with the bridge
  stopped (`usb_tx_poll_drain()` waited 10 ms per write for transfers
  Windows never collects). On such a build keep the bridge running across
  reboots, and check pre-arm before calling a board faulty.
- After a ChibiOS submodule bump, check the build relinked the vehicle
  (`Tools/RP2350/README.md`); for RXDELAY 3, objdump `rp_clock_init` for
  `bic.w ... 0x700` and `orr.w ... 0x300`.

## Logs

The quad's and the wing's logs are kept under the support log root's
`raspberrypi/` folder, not in this repository. Copy one to a scratch
directory before reading it; the 9p mount is slow.

| Folder | Logs |
|---|---|
| `release-testing/` | 2026-10-30 to 2026-11-07, logs 2-9 |
| `release-testing/alpha2/` | 2026-11-23, logs 12-14, and `high-speed/` log 15 |
| `iflight5/alpha2/` | 2026-12-05 on alpha2 `8d7e3988`, logs 16-19 (16 and 17 never armed); 2026-12-09 logs 26-27, on the ground, transmitter off and on |
| `iflight5/alpha3/` | 2026-12-11, logs 29-32 (`INS_ACC_ID` 4456706, `STAT_BOOTCNT` 98, 99, 102, 103), on `763b0cbc` (`alpha3-auto-acro`: alpha3 `fc02224b89` plus ten AutoAcro commits, reporting "alpha2"): 29 Loiter, 30 one float loop, 31 and 32 two displays cancelled at moves 9 and 10 |
| `Chupito/` | the wing: MAVProxy's `logNN.bin` with a `mav.tlog` |

Read them with `tools/logpickle.py` first, then `ft_porthealth.py`,
`ft_glitch.py`, `ft_imuyaw.py`, `ft_magcheck.py`, `ft_gaps.py` and
`ft_pdiff.py`.

## Simulation on hardware

Simulation-on-Hardware steps the physics once per main loop by
1/`SIM_RATE_HZ` (`hal.simstate->update()` at the end of
`AP_Scheduler::loop()`). `SIM_RATE_HZ` defaults to 400 off SITL, but
RPI_UAVFC runs Copter at 200 Hz, so the simulation ran at half speed: GPS
position moved 0.50 m a second per m/s reported. On 2026-12-07 that made
AutoAcro's float loop take 3.3 s to the top against 1.5 s on a desktop and
abort 25 m low, with EKF3 glitch and vibration errors, and an afternoon
went on scripts, AHRS and parameters before the cause was found. With
`SIM_RATE_HZ` 200 the full 20-move display flew on EKF3. On any such board
check `SIM_RATE_HZ` equals `SCHED_LOOP_RATE` first; the ratio of GPS
position change to `GPS.Spd` must be 1.00.

The variant `libraries/AP_HAL_ChibiOS/hwdef/RPI_UAVFC-SimOnHW/` is local and
untracked in the RP2350 checkout: it needs `chibios_board.mk` copied from
RPI_UAVFC, sets `SIM_RATE_HZ_DEFAULT` 200, and in one copy embeds
`Tools/autotest/models/Rise255.json` from `auto-acro-4.7` with
`AP_SIM_FRAME_STRING "X:@ROMFS/models/Rise255.json"`. AutoAcro needs the
`auto-acro-4.7` Lua bindings cherry-picked. Run it with `BRD_IDLE_STATS`
1 and `SCHED_OPTIONS` 1; thread statistics cost a lot (18-53 runs a second
with them on).

Lua on it, 2026-12-07, AutoAcro's display with thread statistics off: 38.3
runs a second as built; 41.5 with the Lua VM and GC in SRAM (VM benchmark
15-32% faster); 51.1 without the per-run full collection, heap 43-81 KB
against 42-49. Without the per-run collection a script that never closes
files exhausts FATFS's 16 slots (531 of 560 opens failed); collecting after
runs that made a file handle fixes it (0 of 440). LuaParamLockdown and
LuaMAVLinkTarget fail on #35513's branch with or without images, unrelated.
