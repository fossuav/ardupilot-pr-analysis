# AP_InertialSensor: LSM6DSV: filter like the ICM-42688, and read a non-primary IMU at twice loop rate

**Open as [#35774](https://github.com/ArduPilot/ardupilot/pull/35774)**,
opened 2026-12-21 from `andyp1per/pr-lsm6dsv-filters`. Head
`e2cd5c3a2b`. Record written 2026-12-21.

| commit | subject |
|---|---|
| `95ed3f18b9` | AP_InertialSensor: LSM6DSV: configure the filters for the backend rate |
| `b37230b67d` | AP_InertialSensor: LSM6DSV: filter the gyro like the ICM-42688 at 1kHz |
| `526107c59e` | AP_InertialSensor: LSM6DSV: hold the accel near 200Hz at 4kHz and 8kHz |
| `e2cd5c3a2b` | AP_InertialSensor: LSM6DSV: read a non-primary IMU at twice loop rate |

## Status (one line)

AP-Review COMMENT at `e2cd5c3a2b` (2026-12-21): the register values and
the read rate check out; it asks for a before/after flight log with FFT
on a 1 kHz LSM6DSV. Not flown, no hardware test. On the SFD beta from
topup18.

## What it does

The filter settings, from ST's AN5763, chosen to match the ICM-42688:

| rate | gyro before | gyro after | ICM-42688 gyro | accel before | accel after | ICM-42688 accel |
|---|---|---|---|---|---|---|
| 1kHz | 342Hz | 195Hz (LPF1_G_BW 001) | ~195Hz | 100Hz | 100Hz | ~177Hz |
| 2kHz | 491Hz | 491Hz | ~425Hz | 200Hz | 200Hz | ~210Hz |
| 4kHz | 528Hz | 528Hz | ~819Hz | 400Hz | 200Hz (ODR/20) | ~213Hz |
| 8kHz | 537Hz | 537Hz | ~974Hz | 800Hz | 178Hz (ODR/45) | ~213Hz |

At 1 kHz the gyro change costs 7.4 degrees of lag at 20 Hz, about 1 ms;
the total, 18.3 degrees, is under the ICM-42688's 21 with TDK's UI filter
delay. The case is the datasheets': no FFT of an LSM6DSV at 1 kHz has
shown aliasing yet. `LSM6DSV_ACCEL_LPF2_BW`, a fixed accel override no
board sets, is removed.

With the fast rate loop a non-primary LSM6DSV is read at twice loop rate
(at least 400 Hz, at most 1 kHz, and at least twice the FIFO keep-up
rate), as Invensensev3 does through `set_primary()`.

## Evidence

- Renode (tier 2), AcctonGodwit_GA1 with two LSM6DSVs at 2 kHz,
  `FSTRATE_ENABLE` 1, a 400 Hz loop, `EK3_PRIMARY` switched 0, 1, 0: SPI
  transactions 7912/s on master to 5612/s, both IMUs healthy at about
  1950 Hz, no IREG records. The fast loop waited 1.17 and 1.35 ms at the
  two switches against 0.53 ms otherwise, once each. The model does not
  model the filters, so the filter change itself is datasheet only
  (tier 3).
- Built for SITL, AcctonGodwit_GA1 and DAKEFPVH743Pro.

## With #35757 and #35568

- #35757's gyro noise check takes the LSM6DSV's bandwidth at 1 kHz as
  the LPF2 table's 342 Hz, with LPF1 off. With this PR the LPF1 + LPF2
  table's 195 Hz applies (DS13476 table 63, DS13510 table 64, DS13511,
  DS15060), and 342 Hz would read the gyro's noise density 1.32 times too
  low. Whichever of the two lands second changes it; see `35757/`.
- #35568 edits the same `configure_accel()`; git merges the two, and
  whichever lands later needs a rebase.

## AP-Review at `e2cd5c3a2b`: COMMENT (2026-12-21), not yet answered

- Low: LPF1 on at 1 kHz on every LSM6DSV left at 1 kHz (DAKEFPVF405, or
  any IMU out of `INS_FAST_SAMPLE`) adds about 7.4 degrees at 20 Hz to
  existing tunes, on the datasheet's case alone. It asks for the flight
  log with FFT the PR lists as to do.
- Noted only, as Invensensev3 does the same: a new primary's first slowed
  read pushes its backlog into the rate loop; a slowed secondary stays
  slow once the fast loop is turned off; above a 555 Hz loop the 1 kHz
  cap holds a non-primary below 1.8 times loop rate.

## On the SFD beta

Carried in topup18 (2026-12-21), the four commits after #35568's driver
commit; the picks differ from the PR only in context. None of the flight
card's airframes has an LSM6DSV (it is on ARK_FPV rev 1, the Kakute H7s,
Pixhawk 6C and 6X, and the DAKEFPV boards). Not flown.

Still to do: a flight on an LSM6DSV at 1 kHz and on a fast sampled one,
with FFT before and after.
