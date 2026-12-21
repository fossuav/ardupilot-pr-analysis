# AP_InertialSensor: LSM6DSV: let a board run the LSM6DSV32X at 32g

**Open as [#35568](https://github.com/ArduPilot/ardupilot/pull/35568)**,
opened 2026-12-05 from `andyp1per/pr-lsm6dsv32x-32g`. Head
`b1b6ef6bfd`. Record written 2026-12-21.

| commit | subject |
|---|---|
| `a5542bd7bc` | AP_InertialSensor: LSM6DSV: let a board run the LSM6DSV32X at 32g |
| `4de739e60e` | Tools: renode: model the LSM6DSV accelerometer range |
| `b1b6ef6bfd` | Tools: renode: fit an LSM6DSV32X where the board runs it at 32g |

## Status (one line)

AP-Review ACCEPT at `b1b6ef6bfd` (2026-12-07). Off by default and no
board sets it, so no firmware changes; the 32g path has not run on real
hardware or in flight. The driver commit is on the SFD beta from
topup18.

## What it does

`define LSM6DSV32X_ACCEL_32G_ENABLED 1` in a hwdef gives the 32X its
+-32g range code (CTRL8 bit 2, FS_XL 11) and 0.976 mg/LSB scale, sizes
the batch sampler's int16 samples for 32g, and counts clips from 29.5g
as the Invensense 32g drivers do. The gyro stays at +-2000 dps. A board
that turns it on should recalibrate its accelerometers. Opt-in because
#33293 kept the 32X at 16g until 32g had flown.

## Evidence

- Build (tier 2): ARK_FPV copter byte-identical to master with
  `--consistent-builds`; 72 bytes larger with the define set. On the SFD
  beta's topup18, ARK_FPV 139,848 bytes free, 139,776 with the define.
- Renode (tier 2), ARK_FPV with the define and its LSM6DSV fitted as a
  32X: devtype 0x42 identified, RAW_IMU 999 mG at rest; the same firmware
  against the model's old fixed-16g encoding reads 1999 mG, so a range or
  scale mismatch shows.
- The range code and scale are those PX4 (PX4/PX4-Autopilot#28512) and
  Betaflight (betaflight/betaflight#15659) use on ARK FPV rev 1, where
  the part read 1 g at rest on the bench. Neither reports a flight.

## With #35774

Both edit the defines above `configure_accel()` and its body; git merges
them, and whichever lands later needs a rebase. On the SFD beta #35774's
commits sit after this one.

## On the SFD beta

Only the driver commit (`a5542bd7bc`) is carried, from topup18
(2026-12-21): the two Tools/renode commits model the part in Renode,
which 4.7 does not have. No SFD hwdef sets the define. Not flown.

Still to do: a bench check and a flight on ARK FPV rev 1 with the define
in its hwdef.
