# SITL: give the u-blox NAV-PVT speed accuracy in mm/s

**Merged as [#35754](https://github.com/ArduPilot/ardupilot/pull/35754)**
on 2026-12-21 by peterbarker (merge `29a4b5d319`). Opened 2026-12-19 from
`andyp1per/sitl-ublox-pvt-sacc`, head `9c9a38a056`. Record written
2026-12-21, after the merge.

| commit | subject |
|---|---|
| `dadb85bd2c` | autotest: allow Plane 40 s to resume GPS after jamming |
| `9ab7303011` | SITL: give the u-blox NAV-PVT speed accuracy in mm/s |
| `9c9a38a056` | autotest: check the simulated u-blox's speed accuracy |

## What it fixed

Since #26927 (`c08d982c0c`) SITL's u-blox filled NAV-PVT's sAcc, in mm/s,
with NAV-VELNED's value in cm/s, and the driver reads NAV-PVT and ignores
NAV-VELNED once it has it. So every simulated speed accuracy reached the
driver at a tenth of its size: a `SIM_GPSn_VERR` under 3 m/s on Copter
reached the EKF only as its 0.3 m/s noise floor, and the jammer's 50 m/s
arrived as 5. Found while testing #35637, whose option widens the GPS
velocity check by the receiver's speed accuracy.

## Evidence (tier 2, SITL)

- Rover `GPSSpeedAccuracy` sets `SIM_GPS1_VERR_X` 0.5 and waits for
  GPS_RAW_INT to report 500 mm/s; master reports 50 and fails it.
  `JammingSimulation` now needs a speed accuracy above 10 m/s, which
  master never reaches.
- Plane's `Deadreckoning` and `DeadreckoningNoAirSpeed` resume GPS 24-26 s
  after the jamming stops, against 13-15 s: the EKF waits for its 5 s
  speed accuracy envelope to fall below Plane's 1.5 m/s and then for 10 s
  of passing checks, at most 27.5 s, so the first commit allows 40 s.
- `EKFlaneswitch`, `PlaneDAATakeoffModeCarriedNoReaction` and Copter's
  `GPSWeightedBlending` pass before and after.

AP-Review ACCEPT at `9c9a38a056` (2026-12-20); peterbarker's optional
cleanups on the new test were left for a later change.

## For SFD

Not carried: it is SITL and autotest only. A SITL test on the beta that
sets a velocity error or jamming sees speed accuracies ten times smaller
than one built on master after the merge, so a test that differs between
the two may need this first. The beta's ArduPilot-4.7 base does not have
it.
