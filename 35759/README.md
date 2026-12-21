# AP_InertialSensor: correct BMI088 accelerometer clip limit

**Open as [#35759](https://github.com/ArduPilot/ardupilot/pull/35759)**,
opened 2026-12-19 from `andyp1per/pr-bmi088-clip-limit`. Head
`3dfb67366b`, one commit. Record written 2026-12-21.

## Status (one line)

AP-Review COMMENT at `3dfb67366b` (2026-12-19), one low finding,
answered 2026-12-20 and left as is. Not run on hardware; SITL has no
BMI088. On the SFD beta from topup15.

## What it does

The driver runs the BMI088 at 24g but counted clips from 15.5g, the
default for 16g sensors, so knocks it measured correctly showed as
clipping in `VIBE.Clip` and the VIBRATION message. It now counts from
23.5g, 0.5g under the range as on the 16g IMUs. The BMI085 runs at 16g
and keeps 15.5g. 65 boards list a BMI088. Lower clip counts are all a
user sees; #35758's warning reads the same count.

## Evidence

- Flight (tier 1, one log with raw IMU logging): an impact put 19 BMI088
  samples over 15.5g, peaking at 23.9g, while the board's other IMU
  peaked at 25.9g. 2 of the 19 are over the new limit.
- Over the logs #35758 was scored on, 0 of 227 logged BMI088 periods
  warned under the old limit (see `35758/`).
- Build: +28 bytes on MicoAir743.

## AP-Review at `3dfb67366b`: COMMENT (2026-12-19)

- Low: clipping is tested after calibration and rotation, so at an odd
  `AHRS_ORIENTATION` (yaw 45 puts 24g at about 17g per axis) or an accel
  gain under about 0.979 real saturation can go uncounted. Answered
  2026-12-20: left as is, as the 16g drivers have the same gap, no board
  in the tree mounts a BMI088 at an odd angle, and counting the raw axes
  as well would count most clips twice, so it belongs in a change to all
  the drivers.
- CI: one failed job, Plane's DeadreckoningNoAirSpeed at 300.17 m against
  a 300 m limit; it passed on #35758 from the same base, and SITL does
  not run this driver.

## On the SFD beta

Carried from topup15 (2026-12-19), applying to 4.7 as it is. The T25s
and TD25 (MicoAir743v2) carry a BMI088 and will log fewer clips with it.
No flight on the beta has yet been checked for BMI088 samples between
15.5g and 23.5g, so the new limit has no flight evidence of its own.
