# STM32 test boards

The STM32 boards on Andy's bench, used for on-target measurements
(#35550, #35358 and others), and what to watch for. Moved here from
per-machine notes on 2026-12-13.

## TBS_LUCID_H7

STM32H743 at 480 MHz, two IMUs, a double EKF; supplied 2026-12-04. COM29 is
MAVLink and COM28 SLCAN; its bootloader enumerates as COM27.

- Flash with Windows `python.exe Tools/scripts/uploader.py --port
  COM27,COM29 file.apj`. Name its own ports only: a wildcard also probes
  the RP2350 board on COM15, which another session may be using.
- Run its bridge on a port other than 5770, which the RP2350 sessions use
  (5791 worked). A WSL listener receives STATUSTEXT only after it sends a
  GCS HEARTBEAT, as the autopilot sends text only on links it has heard.
- It can drop off USB entirely after an upload, COM29 and COM28 both gone
  (2026-11-24 and 2026-12-08): unplug and replug it.
- It arrived running Copter `91399996`, a build not in any repository here,
  and was left on clean master `e87d40e0`; its parameters are backed up in
  `35550/tbs-lucid-h7-params-before.txt`.
- On the bench without GPS, EKF3 stays at stateIndexLim 15 and
  force-resets about every 21 s.
- Peripherals (2026-12-14): an HDZero on SERIAL3 (DJI port, MSP
  DisplayPort) and a Crossfire receiver with a TBS VTX on SERIAL6 (RCIN),
  both on the battery; the HDZero gets hot within minutes on the bench, so
  power it only for short windows. On 2026-12-14 it ran alpha3 `ba345ce4`
  and is back on it after the #35670 HDZero tests, with its settings
  restored over MAVLink (`VTX_ENABLE` 0, `MSP_OPTIONS` 0,
  `SERIAL6_PROTOCOL` 23, the hidden `VTX_*` back at 0 and `VTX_TYPES`
  15). `35670/data/tbs-lucid-h7-params-2026-12-14-restored.txt` is the
  full-precision set after the restore; the earlier
  `...-before-hdzero.txt` was written with 6 significant digits, so its
  calibration values are not to be written back from it.

- **2026-12-25:** it runs a build of its own, `8db72a48`, used for the
  measurements in `35852/`, `35853/` and `35855/` and restored after them:
  firmware and bootloader byte-identical, 1629 of 1629 settings. The firmware
  was in no repository, so it was read back over MAVFTP from `@SYS/flash.bin`
  and wrapped as an `.apj`. Settings read straight after a reboot came back
  short (1626) with one wrong value: wait for the boot to finish before
  comparing. `BARO1_GND_PRESS` cannot be set.
- Its SD card is on SDMMC, so it cannot test an SPI SD card change.

## SpeedyBeeF405AIO

STM32F405, single EKF lane, added 2026-12-04, on COM37; its bootloader
comes up on COM37 too, so `--port COM37` alone flashes it. It runs Copter
4.6.0-beta5 (`1cfc2ea1`), built from its own commit and restored to it with
its parameters unchanged (backup `35550/speedybee-f405aio-params-before.txt`).

- It boots in Loiter (`INITIAL_MODE` 5) with no receiver, so a forced arm
  fails on "Need Position Estimate": set Stabilize over MAVLink first.
- Its battery failsafe is RTL/Land (`BATT_FS_LOW_ACT` 2, `BATT_FS_CRT_ACT`
  1), which fires on USB power and disarms: hold both at 0 while armed.
- No scripting, and dataflash logs, so MAVFTP cannot fetch them.
- On a current master, a triple notch on its 4 kHz gyro saturates the
  400 Hz loop (SYS_STATUS load 1000) at 12 notches, after which it answers
  no parameter reads. Its own setting is ESC-RPM, 4 notches.
- Restoring 4.6.0-beta5 in a worktree used for newer master first failed
  on the nested `modules/mavlink/pymavlink` pin: update submodules
  recursively and `./waf clean`.

## Measuring on these boards

- Time on-target code with the DWT cycle counter inside `chSysLock()`, not
  `AP_HAL::micros()`. A micros window counts preemption by the 2 kHz IMU
  thread and varied with how each build lined up with it: it gave 70
  against 118 us for a change that really costs 30 against 35 us.
- Compare builds only within one session. The same master binary gave a
  CovariancePrediction total of 30,450 cycles in the morning and 33,360 in
  the evening on the H7 (cache layout), and 25,172 against 26,922 on the
  F405 (filter state), while the block measured stayed put.
- Load without a probe: with `BRD_IDLE_STATS` 1 each read of
  `@SYS/threads.txt` starts with `ThreadsV3 LOAD=..%`, the idle thread's
  busy share since the previous read; it agreed with J-Link PC sampling to
  0.6 points (2026-12-08, #35358). 1 MB boards compile it out: configure
  with `--define AP_CPU_IDLE_STATS_ENABLED=1` for the F405.
- On an H743 the compile options of a hot function's file matter: the
  notch's sine and cosine ran 0.9 points of CPU slower built at the
  default -Os in `AP_Math.cpp` than at `NotchFilter.cpp`'s O2. A
  `push_options`/`optimize("O2")` region fixed it (`35358/`).
