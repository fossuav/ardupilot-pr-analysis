# PR 35649: Copter: option not to turn the vehicle for fast EKF yaw corrections

https://github.com/ArduPilot/ardupilot/pull/35649, opened 2026-12-13 from
andyp1per `pr-yaw-correction-absorb`, head `413c721a0e`, six commits.
AP-Review's fourth round (2026-12-13 20:07) gave ACCEPT; labels Copter,
EKF, AIReview; no human review yet. This record was first committed on
2026-12-18 as `pending-yaw-absorb/`, wrongly headed "not a PR": nothing
here recorded the PR until then.

The six commits flew on the RP2350 quad inside `alpha3-auto-acro`
(`4994ca9b9b` to `8346ad8e55`): five are patch-identical to the PR's, and
the Copter commit (`93548cd527` against the PR's `4db5562228`) differs in
context lines only (`git range-diff`), so the flown code is the PR's.

| Commit | What |
|---|---|
| `4994ca9b9b` | AP_Math: `wrap_PI_exact`, leaves an angle within +-pi unchanged, unit test |
| `fc257b0f0d` | AP_NavEKF3: sums the output's tracking corrections about the earth vertical (primary core), no behaviour change |
| `6b41bb15b3` | AP_AHRS: `get_yaw_correction_sum_rad()`, followed across estimator changes and attitude resets |
| `982c026a5e` | AC_AttitudeControl: `shift_attitude_target_yaw_rad()` |
| `93548cd527` | Copter: `FLIGHT_OPTIONS` bit 4 (16) rotates the attitude target with the part of each loop's correction faster than 1 deg/s; bit 3 left unused (REQUIRE_POSITION_FOR_ARMING in 4.6.0-beta1 to beta3) |
| `8346ad8e55` | autotest: `AbsorbFastYawCorrections` |

The problem it answers, from its commit message: a copter holding heading
often yaws by itself just after take-off, by 10-100 deg over a few
seconds, as the EKF corrects the in-flight yaw alignment it took 2.5 m up
at climb current. The autotest (`SIM_MAG_MOT_X` 5, ACRO take-off): 70-86
deg turned with the option off, 3-6 deg with it on while the EKF corrects
28-31 deg; a 0.3 deg/s gyro bias learned in Loiter drifts the heading 2
deg with it on. The commit's comment cites 154 replayed flight logs (at
most 7.7 deg flown after a yaw reset, a median 0.06 deg a minute unflown
in steady flight); where those replays are recorded is not known here.

## Status (one line)

2026-12-18: flown on the RP2350 quad (logs 34-35) at the PR's code; ran
at small size in Loiter, and was on unmeasured through an AutoAcro display,
where it also acts (below). The commit message lists the modes it acts in
and leaves Guided's rate path out; the PR description names it since
2026-12-18, Andy's choice for now. The quad has no
take-off yaw, so these flights show it doing no harm, not its fix.

## Where it acts

The option rotates `_attitude_target`. In Stabilize, Acro, Alt Hold,
Loiter and PosHold the heading is held by integrating a rate into that
target, so the rotation stays. Guided's rate path
(`input_rate_bf_roll_pitch_yaw_rads`, which a script reaches through
`set_target_rate_and_throttle`) integrates the same target, so the option
acts there too, which the commit message does not say; AutoAcro flies
its figures that way. `input_quaternion` re-aims at the commanded
attitude every loop, so an earth heading is still turned to, at the
shaper's yaw rate.

## Flown (2026-12-18, logs 34 and 35)

`alpha3-auto-acro` `8346ad8e55` on the RP2350 quad (`4456706`, boots 113
and 114), `FLIGHT_OPTIONS` 16, with #35637 on (`../35637/`). The yaw
correction sum is not logged, so the measures are built from what is:
the EKF's correction is the change in `ATT.Yaw` less the bias-corrected
gyro turn (`IMU` at 100 Hz, `XKF1` gyro bias), and with the yaw stick
centred nothing but the option moves `ATT.DesYaw` in these modes, apart
from the yaw shaping still slowing a stick turn (hence the 3 s hold).

- Log 34, `tools/bit4_quiet.py`: with the yaw stick centred 3 s or more
  (27 s of the flying), 24 of the 10 Hz steps had a correction faster
  than 1 deg/s, -3.41 deg in all. The target moved -2.09 deg with them,
  against -2.01 predicted (each step's correction less 1 deg/s of it),
  and the gyros turned +0.33 deg. So it ran, as designed, at a size no
  pilot would see. Over all stick-quiet steps a fit gives target step =
  0.77 x correction + 0.39 x gyro turn, the second term the shaping tail.
- Log 34, `tools/yaw_after_takeoff.py`: after each of the three in-flight
  yaw alignments the EKF corrected -0.6, +3.7 and -4.2 deg over 10 s. The
  yaw stick was in use in every window (12-15% of samples outside the
  deadzone), so the card's hands-off take-off was not flown, but there
  was no large correction to absorb: this quad, `COMPASS_MOTCT` 2 and an
  IST8310 at 5.9 mG/A since 2026-11-23, does not show the take-off yaw.
- Log 35: on through AutoAcro's display (13 moves). 10 Hz attitude
  through 650 deg/s figures cannot show what it did. The Immelmann's arc
  lag (+8.2 deg mean) and the pivot loop's settle (-1 deg in 0.29 s)
  match logs 31-32's (+8.8/+8.0, -2/-3 in 0.30 s), which flew without it.

Posted on the PR on 2026-12-18 (issuecomment-7843213513), with "Tested on
hardware" ticked and a testing line for these flights.

## Flown on the throw quad (2026-12-18, logs 22 and 25)

The SFD beta's 4.7.4 refresh1 topup7 (`3e6a4e1e`) carries the six
commits at `413c721a0e`; `git range-diff` shows context only, with the
AP_AHRS commit ported onto 4.7. The throw quad (TBS_LUCID_H7) has had
`FLIGHT_OPTIONS` 16 stored since its first SFD setup in November, when
bit 4 meant nothing, so both flights ran the option from boot without
anyone choosing it. Bit 4 was never defined upstream either, but a value
stored while a build ignored it becomes live with this PR.

- Log 22 (3408138/124), Loiter, the yaw stick in use most of the flight.
  The in-flight yaw alignment moved core 0's yaw 3.5 deg and core 1's 0.6,
  taken as a reset (`ATT.Yaw` and `ATT.DesYaw` together). After it the
  primary core's corrections, `XKF1.Yaw` against the bias-corrected gyro's
  earth-frame turn in 0.1 s steps, came to at most 5 deg in a 5 s window
  (134.6-139.6 s), under 2 deg in every other, and -0.2 deg over the
  flight. Coarser than log 34's stick-quiet measure above, and with the
  stick in use the hold could not be judged.
- Log 25 (3408138/128): on through 131.6 s of ACRO. Its in-flight
  alignment (4.2 s after take-off) stepped core 0's yaw -1.9 deg, taken as
  a reset, and with the yaw stick centred the EKF corrected -3.3 deg in
  the 10 s after (`tools/yaw_after_takeoff.py`), the vehicle turning -2.8.
  `tools/bit4_quiet.py`, steps with the vehicle turning under 2 deg/s: a
  correction of +3.59 deg, the target moved +2.61, the vehicle -0.88.
- Log 27 (3408138/133, 2026-12-18, a static notch tuner hover in Alt Hold,
  hands off yaw): the alignment 13.2 s after take-off stepped the yaw 0.2
  deg; the EKF then corrected -5.2 deg in 10 s while the vehicle turned
  +0.9. Over 84 s with the yaw stick centred, 23 steps carried corrections
  faster than 1 deg/s, -5.57 deg in all: predicted absorbed -4.07, the
  target moved -4.26, the vehicle turned +0.92. Without the option the
  vehicle would have turned about 5.6 deg for them. Andy saw no twitch.
- Log 22 and log 26 had the yaw stick in use 47-77% of the 10 s after
  their alignments, so they are not judged, and `bit4_quiet.py` reads
  core 0 only, while log 22 flew long stretches on core 1.
- This quad's alignments are small (0.2-3.1 deg, corrections 1-7 deg over
  10 s), so as on the RP2350 quad it shows the option doing its part, not
  the large take-off yaw it is for.

## Open

- A take-off that gives it something to absorb: hands off yaw for 15 s
  after the alignment, ideally with `COMPASS_MOTCT` 0 for one Alt Hold
  flight, against the same take-off with the option off.
- Decide whether it should act in Guided's rate path, and say so in the
  commit message and the PR description either way; until then keep it
  off for AutoAcro. 2026-12-18: Andy chose to describe it for now; the PR
  description's list of modes ends "and Guided when it is given rate
  targets, as a script does through `set_target_rate_and_throttle`". The
  commit message still leaves it out.
- `LOG_BITMASK` bit 0 for `ANG` at the loop rate, so the measure above is
  not limited by 10 Hz `ATT`. Not on the RP2350 quad (Andy, 2026-12-18): its
  microSD's SPI path is too slow for fast attitude logging, so the Guided
  measurement flies on a different quad.
