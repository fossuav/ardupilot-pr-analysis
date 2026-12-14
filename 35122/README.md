# PR #35122 - AP_Notify: show a non-GPS position on RGB LEDs

## Status (one line)

Open upstream since 2026-11-11, head `2939e3daca`, still merging cleanly
with master on 2026-12-14. No human or AI review yet. The SFD beta carries
it with the option turned on in its hwdefs, in place of the local LED
commits it replaced in refresh15. This entry exists so the archive covers
every PR the SFD beta carries.

## What it does

A copter flying on optical flow without GPS shows the same LED as one with
no position at all (blue), though Loiter accepts the flow position. With
`AP_NOTIFY_RGBLED_NONGPS_POSITION_ENABLED` (off by default), when the
active estimator uses no GPS and has a horizontal position, the disarmed
LED shows 0.3 s green, 0.3 s blue and 0.4 s dark, and the armed LED solid
green. GPS states keep priority; a source set that uses GPS stays blue
until its fix arrives. The position test is the one
`Copter::ekf_has_relative_position()` uses, so no origin is needed.

## Evidence

From the PR description: an earlier 4.7-based version was bench-tested on
an optical-flow copter (the position states on a flow source set, blue on a
GPS set with no fix); this branch has been built, not run on hardware.
MatekF405 copter is byte-identical to master with the option off and 128
bytes larger with it on. The LED is not visible in a flight log, so no SFD
flight shows it either way.

## Design choices a reviewer may raise

From the PR description:

- The disarmed rhythm is one no other state has. A green double flash in
  the pre-arm-failing rhythm, and half-second green/blue in the GPS-glitch
  rhythm, were rejected: each differs from an existing state only by yellow
  against green, which a red-green colour-blind pilot or an LED with a weak
  red channel cannot separate.
- The LED reads the AHRS directly, as the location test beside it does; a
  new flag pushed from `AP_AHRS` would cost every board flash.
- The option needs AHRS and GPS and stops with an `#error` otherwise
  (AP_Periph builds AP_Notify without AHRS).
