# PR #35615 - Copter: run the EKF failsafe without an EKF origin

[ArduPilot/ardupilot#35615](https://github.com/ArduPilot/ardupilot/pull/35615),
opened 2026-12-10 at `9d0932a4eb` (andyp1per:pr-ekf-fs-no-origin, on
master `2def6cfed0`). Two commits:

- `6730e98d82` Copter: removes the return at the top of `ekf_check()`
  when the AHRS has no origin.
- `9d0932a4eb` autotest: `EKFFailsafeNoOrigin`.

Found while measuring the removal of #34380's flow height limit
(`../34380/README.md`, "2026-12-10: removing the limit everywhere"):
with no origin a flow copter that lost relative position got no
failsafe, and kept climbing with the stick. Andy chose to fix this
first, as the backstop for the cases the removal leaves (EKF2, a range
finder short of its configured maximum, no usable height source).

## History of the return

`277e3d8675` (Randy Mackay, 2015-07-16, no message body) added it, when
the check also returned while disarmed and a missing position failed
it. `5babe93201` (2021-02-11) added `has_ever_passed`: the failsafe acts
only once the checks have passed. A GPS copter before its first fix
never passes them (no relative position source; EKF3's `readyToUseGPS`
needs `validOrigin`, EKF2's GPS navigation starts in the step that sets
the origin), so the return has since only kept the failsafe off for
copters navigating with no origin.

## Measured (SITL, tier 2)

Copter `fsmaster` (master `2def6cfed0`) against `fsfix` (`6730e98d82`).

| check | master | fix |
|---|---|---|
| `EKFFailsafeNoOrigin`, EKF3 | fails: no "position lost" | passes |
| `EKFFailsafeNoOrigin`, EKF2 (`--force-ahrs-type=2`) | fails | passes (arms and takes off in LOITER) |
| LOITER and LAND landings in range, no origin | (guard hid any failsafe) | 4 of 4, disarmed 13.2-15.6 s, no EKF text |
| 39 Copter tests without GPS or on flow | - | all pass |

New failsafe texts on the fix against master, same tests:
FlowAidingRestartsWithoutYawFusion and OpticalFlowFocusAlt ("EKF
Failsafe", no mode change: ALT_HOLD), FlowGyroZBiasNoYawReference,
LoiterFlowBrakeOvershoot, LoiterNoCompassYaw ("position lost" while
disarmed). AutoRTLRecursionInAuto, BatteryFailsafeBrakeLandNoGPS,
OpticalFlowQuality, ThrottleFailsafe and FenceBreachEKFFailsafeLand print
the same on master (they have an origin from GPS first).

The first regression run stopped at `CANGPSCopterMission`, which is not
in Copter's suite; the rest were run separately.

## Review (full /pr-review, 2026-12-10)

Claude reviewers per commit and a Codex cold read. Taken: collect
STATUSTEXT from before the reboot (the ground after boot is what the
return protected); take off in LOITER, which works with no origin; check
the origin again after the fault; commit message to say it is on by
default and how to turn it off (FS_EKF_THRESH 0), that the vibration
check's innovation test now runs with no origin (`variances_valid` is
set in `ekf_over_threshold()`), and what else sets an origin
(AHRS_OPTIONS recorded origin, beacons). Measured and refuted: an EKF2
failsafe at arming from a predicted position latched on the ground
(the test arms and takes off in LOITER on EKF2). Left, already true with
an origin and listed under the description's detail heading: a failure
that starts disarmed is not raised again at arming; a DCM fallback
receives the yaw reset and lane switch requests; flow that arrives but
is rejected can keep the relative position flag; a traditional heli
refuses LAND before runup.

Conflicts: none with #32514; #34696 adds lines beside the removed
return, a one-hunk rebase for whichever merges second.
