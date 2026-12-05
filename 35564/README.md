# PR #35564 - APM_Control: reset fixed-wing input shaping to the demand at rest

[ArduPilot/ardupilot#35564](https://github.com/ArduPilot/ardupilot/pull/35564),
opened 2026-12-05 at `af257f2d14` (andyp1per:plane-fw-shaper-reset, on
master `50199ec623`). There are two commits:

- `22ecc81d1a` is the fix in `AP_FW_Controller.cpp`.
- `af257f2d14` is the autotest `FBWAPitchShapingResume`.

The PR has not flown.

## What it fixes

While the fixed-wing angle loop skips input shaping, `run_angle_control()`
reset the shaper on every loop to the demand, moving at
`angle_err / tau`. It skips shaping when:

- the Euler roll is 90 degrees or more (pitch);
- roll recovery is running;
- the accel limit is 0;
- autotune is running.

When shaping resumed, the target therefore started at the demand already
moving past it, and the jerk and accel limits carried it on. The fix
resets the shaper to the demand at rest, as Copter's unshaped attitude path
does (`AC_AttitudeControl.cpp`, the `else` of
`input_euler_angle_roll_pitch_yaw_rad`).

Found in a real flight, the flight wing's log 48 of 2026-12-05
(`../32995/bench-2026-12-05-wing.md`, section 2). In a TAKEOFF hand launch
held about 85 degrees nose-up:

- the Euler roll passed 90 degrees for 0.4 s;
- the pitch target was reset to the demand of the moment, 0 degrees, at
  -170 deg/s;
- when shaping resumed, the target ran to -67 degrees against a 20 degree
  demand, and the wing was flown into the ground.

Replay cannot settle this: it is a control-loop change, not an estimator
one.

## Measured (SITL, 2026-12-05, master `50199ec623`)

The test dives at FBWA's pitch floor and turns shaping off with
`PTCH2SRV_ACCEL` 0. It pulls the stick fully back, so the demand is 45
degrees, and turns shaping on again with the pitch about 50 degrees below.
It runs at speedup 20. The table is the final test at the PR head:

| | master | PR |
|---|---|---|
| shaped target past the demand in the 2 s after | 17.3 and 17.5 deg (two runs) | 0.0 deg |
| plane's peak pitch | 64.1 deg | 54.3 deg |

The test fails on master and passes on the PR. Every run was re-made after
each change to the test.

Earlier, with the first scripted version of the same manoeuvre (speedup
100, demand from `CTUN`), master was compared against both candidate
seeds:

| Seed | `PTCH2SRV_RMAX` 90 (SITL default): target past / peak | `RMAX_UP/DN` 0: target past / peak |
|---|---|---|
| master (demand, rate `angle_err / tau`) | 17.5 / 66.1 | 49.7 / 88.8 |
| A: measured angle, rate `angle_err / tau` | 0.0 / 49.7 | 0.3 / 65.8 |
| B: demand at rest (the PR) | 0.0 / 55.5 | 0.0 / 61.5 |

## Measured and rejected

| Change | The argument for it | What was measured | Why not |
|---|---|---|---|
| Seed A: the measured angle with the rate the bypass was commanding (what `reset()` and the rate-only path use) | A bumpless handover: the shaped rate carries on from the bypass's own | Peak 49.7 against B's 55.5 with the SITL rate limit; 65.8 against 61.5 without; target 0.3 past the demand without the rate limit | Its target can pass the demand when the jerk-limited stop needs more room than the error leaves. ATIS logs the measured angle as the target during every bypass, and `ahrs_reset()`'s assumption that `angle_err_deg` is target minus measured breaks. For roll errors over 160 degrees the seeded rate precedes `AP_RollController`'s reversal, so roll could start the wrong way (Codex cold read) |

## The test, and what did not work

- Rolling inverted in MANUAL and switching to FBWA did not stay inverted:
  SITL's plane rolled back to -61 degrees with the aileron centred.
- Rolling FBWA upright from an inverted dive (aux 43) reached the resume
  with only 12 degrees of error. The pitch controller had already pulled
  the pitch to +33 during the roll-out, so master overshot only about 5
  degrees.
- An early metric measured "past the demand" against the current demand
  with the sign fixed at the resume. It counted a stick release 2 s later
  as a 44 degree overshoot, on both builds. Use the demand at the moment
  of each sample, with the sign taken from the error at the resume (the
  test does).
- `PTCH2SRV_ACCEL` 0 takes the same `!should_apply_input_shaping()` branch
  as the inverted case, and is the way into it SITL can hold.

## Review, 2026-12-05

A full `/pr-review` before opening: two Claude reviewers, Codex cold reads
of each commit and of the whole diff, then a second round on the fixed
tree with an audit. No finding left open.

- The fix changed from seed A to seed B on the first reviewer's finding.
  That seed had argued a measured-angle seed from `reset()` and the
  rate-only path, which it called weak precedent. ATIS meaning and
  `ahrs_reset()` were the reasons.
- The test reviewer asked for:
  - speedup 20, because the latency between the stick change and the
    parameter set had made the resume error depend on the host;
  - `wait_pitch` at SITL's -20 degree floor;
  - a sample-count guard;
  - the demand from `ATT.DesPitch`;
  - `PTCH_LIM_MAX_DEG` set after takeoff.
- A reviewer said ATIS logs at 25 Hz. Under SITL's `LOG_BITMASK` it is
  written with ATT by `update_logging10`, about 8.5 Hz. The guard is 10
  samples.

Not covered:

- the roll axis, which takes the same branch through `RLL2SRV_ACCEL` 0 or
  roll recovery;
- `is_inverted()` reading the ill-conditioned Euler roll near vertical,
  and the inverted branch's sign flip of the rate demand, which are left
  as they are;
- flight.

## Reproduce

Run these in a checkout of the PR:

```
./waf configure --board sitl && ./waf plane
Tools/autotest/autotest.py test.Plane.FBWAPitchShapingResume
```

To see it fail, take `libraries/APM_Control/AP_FW_Controller.cpp` from
`50199ec623`, rebuild and run it again.
