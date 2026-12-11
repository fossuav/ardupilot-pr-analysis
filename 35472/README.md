# #35472 Copter: time the fast rate loop by the gyro it takes samples from

Opened 2026-11-30, head `5b4aba7c08` on `pr-rate-loop-primary-gyro`,
stacked on #34642 (`b7da352cc3`), whose SITL gyro rates the test needs.
Found by the SmallFastDrone PR interaction review of 2026-11-28 (a primary
gyro change leaving the rate controller on the old timestep), first fixed
on the SFD branch as refresh5 topup2 (`52dd59dbd7`, `25b3e93d32`,
`547a057d9a`, test `a2ec933cf0`).

## The defect

The fast rate buffer takes the AHRS primary gyro's samples, but the rate
thread timed them by `get_raw_gyro_rate_hz()`, which returned the first
usable gyro's rate whatever instance was asked for. After a lane switch to
a gyro at another rate the PID timestep, motor dt, notch sample rate, DShot
rate, logging and filter divisors and the target interpolation steps were
all wrong by the ratio. Master has the same code.

## Evidence

- Tier 2, SITL, first IMU at 4 kHz (fast sampled), second at 760 Hz: after
  a switch to the second, RTDT.dtAvg stayed 250 us against samples
  1316 us apart (SFD beta base); with the change it reads 1315.8 us.
- RateThreadFollowsPrimaryGyroRate: fails on #34642's head (no rate change
  at the switch), passes with the change, in fixed and dynamic modes.
- The dynamic leg runs at FSTRATE_DIV 2 so that keeping the divisor (an
  earlier version of the fix) fails: it gave 380 Hz on the 760 Hz gyro, the
  final version 760 Hz.
- SITLGyroRate, RateThreadPostFilterGyroLog, DynamicRpmNotchesRateThread,
  ThrottleGainBoostRateThread, CompassMotFastRate, GPSBlendingAffinity and
  the GyroFFT tests pass, except GyroFFT itself, which fails locally on
  master (2 of 2), on #34642's head (3 of 4) and with this change (5 of 5),
  each time as GLOBAL_POSITION_INT stops during its RTL. The change does
  not reach it: FSTRATE_ENABLE is 0 there, so the rate thread is parked.

## Decisions

- The INS answers which gyro feeds the buffer from `_primary`, which the
  AHRS pushes down through `set_primary()`, removing the buffer's call up
  into the AHRS.
- The gyro instance is compared, not the measured rate: the rate is refined
  every second (3999/4000 Hz in SITL) and comparing it set the rates again
  each time it crossed a whole number: 17 rate messages in one run against
  7 with the instance compared.
- On a switch the divisor keeps the attitude rate, rounded (rounding up
  would turn 2000/1999 Hz gyros' divisor 2 into 3, by inspection), bounded
  to at least 1.
- The sample in hand at a switch is timed by the divisor it was taken with;
  using the new one would give a one-sample 5x dt in fixed mode on a
  slow-to-fast switch (by inspection). Queued samples, at most a few of 8, are timed by the new gyro.
- Not changed: GyroFFT has the same mismatch (rate from the first usable
  gyro, window from the primary); re-enabling the fast rate thread after a
  switch skips the rescale; "Rate CPU normal" is the text sent on a switch.

## 2026-11-30: AP-Review round 1 at `5b4aba7c08`, COMMENT

- Should-fix, queued samples timed by the new gyro after a switch:
  answered, not changed. The queue holds at most 8 and more than 2 counts
  as running slow, so one or two samples, beside the step in reading the
  switch itself makes; tagging changes the buffer's element type and API,
  and flushing drops samples. Reply issuecomment-7287085979.
- Minor, fixed modes set the rates twice at a switch back (800 Hz, then
  4000 Hz): taken. A fixed divisor takes FSTRATE_DIV at once, through one
  predicate, `fast_rate_divisor_fixed()`, shared with the existing fixed
  block. The test's fixed leg now fails on the old code (760, 800, 4000
  Hz) and passes (760, 4000 Hz).
- A Codex cold read of that fix found the 1 Hz PID notch refresh took the
  sample in hand's divisor, so a refresh landing on a switch could leave
  the notch set for the old divisor for a second (since the round 3
  change on the SFD branch). It now takes the loop's divisor.

Folded into `a64b3f7359` and `7e356a9cb3` (force push to `7e356a9cb3`,
the tree equal to the pre-squash one). The gyro test and the rate thread
tests pass on the PR branch and on the SFD beta, where the same changes
are topup3's commits on top.

## 2026-12-08: flown, the throw quad's log21 (tier 1)

The SFD beta at `f5dcbedb` carries this PR as topup2's and topup3's
commits. The throw quad (TBS_LUCID_H7, 3408138/109; `INS_GYRO_RATE` 2,
`FSTRATE_ENABLE` 2, `FSTRATE_DIV` 2) switched lanes eight times with
#35366's switch, twice disarmed and six times in flight, between gyros
that do run at different rates: the rate thread printed "rate set to
2018Hz" on IMU0 and "2001Hz" on IMU1 at each switch, and RTDT.dtAvg read
495.5 us and 499.6 us with each primary. In flight FixedWhenArmed took
the fixed divisor branch, and each switch printed one "rate set to", not
the two the round 1 fix removed; the two disarmed switches took the
dynamic branch. Rate errors in the 0.5 s after each switch, 4-19 deg/s,
were within the p95 of flight with no switch, 13-24 deg/s. Not shown: a
1 Hz PID notch refresh landing on a switch. Nothing on top of the PR to
fold.

## 2026-12-11: flown on SFD-O4, logs 120 and 124 (tier 1)

SFD-O4 (3408138/776 and 3408138/782) on the SFD beta at `7cf9f97f`
(code `362ecfb687`), three lane switches in flight by #35366's switch.
The rate thread retimed at each: "rate set to 2019Hz" and "2020Hz" on
IMU1, "1974Hz" back on IMU0, so this airframe's two gyros also run at
different rates. One "rate set to" per switch. Rate errors after the
switches were not measured on these logs.
