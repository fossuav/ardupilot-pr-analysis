# AP_InertialSensor: set the ICM-40609-D's INTF_CONFIG1 as its datasheet requires, and filter it like the ICM-42688

**Open as [#35773](https://github.com/ArduPilot/ardupilot/pull/35773)**,
opened 2026-12-21 from `andyp1per/pr-icm40609-intf-config`. Head
`bed9d5b319`. Record written 2026-12-21.

| commit | subject |
|---|---|
| `832b724ae4` | AP_InertialSensor: set ICM-40609-D INTF_CONFIG1 bits 7:6 to 01 |
| `bed9d5b319` | AP_InertialSensor: run the ICM-40609-D UI filters at 2nd order |

## Status (one line)

AP-Review COMMENT at `bed9d5b319` (2026-12-21): asks for the hardware
read-back the PR lists as to do. Renode and builds only; no hardware
test. On the SFD beta from topup18.

## What it does

- DS-000330 says INTF_CONFIG1 bits 7:6 (EN_TEST_MODE, reset 10) must be
  01 for normal operation. The driver already writes 01 on the IxM42xxx
  parts (483d19f44c, #25332), where TDK confirmed the "stuck gyro" issue;
  the ICM-40609-D was left out. It now gets the same write, 0x51, and
  INTF_CONFIG1 becomes a checked register on it.
- The UI filters run at 2nd order, as the ICM-42688's do (the part
  resets to 3rd), written as constants (0x16, 0x0D) so a failed read
  cannot select the reserved order. At 2 kHz and above nothing changes;
  at 1 kHz the gyro delay falls from 2.3 to 2.1 ms. A separate commit, so
  it can be dropped.

#35757's expected noise for this part, `MIN(aaf_hz, backend_rate_hz/4)`
as its bandwidth, is unchanged by the second commit: the cutoff stays at
ODR/4.

## Evidence

- Renode (tier 2), mRoNexus: master and this branch both boot with the
  ICM-40609-D healthy at 1 kHz, and neither writes IREG records with
  INTF_CONFIG1 checked. The model resets every register to 0, so it
  cannot show the bits changing.
- Built for SITL, mRoNexus and ORBITH743v2; on the SFD beta's topup18
  ORBITH743v2 builds with no warnings.
- Datasheets (tier 3): the DS-000272 v0.7 preliminary reset value was
  0x51, DS-000330 v1.0 gives 0x91. Whether this part has AFSR, which
  01 disables on the IxM-426xx (AN-000447, slightly more gyro noise), is
  not documented.

## AP-Review at `bed9d5b319`: COMMENT (2026-12-21), not yet answered

- Should fix: confirm on a board that INTF_CONFIG1 reads back with bits
  7:6 at 01 (0x51 if the reset really is 0x91) and that no IREG records
  appear. If the part did not hold the byte, the register monitor would
  rewrite it and raise error counts on every pass, which master never
  does on this part.
- Minor: `register_read()` returns 0 on a failed read, so a failed
  startup read would write and monitor 0x40 (CLKSEL cleared) instead of
  0x51. The IxM42xxx path has the same gap.

## On the SFD beta

Carried in topup18 (2026-12-21), both commits. The ICM-40609-D is on
ORBITH743v2 and mRoNexus; none of the flight card's airframes has one.
Not flown.

Still to do on hardware: read INTF_CONFIG1 back, and compare gyro noise
before and after.
