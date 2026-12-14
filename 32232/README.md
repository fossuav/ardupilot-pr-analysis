# PR #32232 - Range finder ground clearance fusion (EKF3)

Analysis archive for [ArduPilot/ardupilot#32232](https://github.com/ArduPilot/ardupilot/pull/32232).
Branch `ek3_gnd_clear` (rishabsingh3003 fork). Head `8bec444e50` (pushed
2026-09-11); the review work started from `a628150687`. Seven commits sit on
top of rmackay9's and rishabsingh3003's, neither of which was rewritten. All
numbers below are SITL; no hardware and no real-flight logs.

### Head superseded 2026-09-29: rebased onto master, head `e6c82440f2`

Rebased onto master on 2026-09-29; the GitHub head is now `e6c82440f2`.
Nothing has been re-measured at this head. Every number below keeps the
commit it was taken on, and any head named above is left as written
because it is the code those numbers came from.

## Status (one line)

Review comments from IamPete1 and tridge answered and replied to on the PR,
an autotest added and A/B'd five ways, the PR body rewritten to the repo
template with the known-issues list below, and four defects recorded that are
in the original two commits rather than in the review responses. The 2026-09-07
automated round was triaged 1 refuted, 3 fixed, 2 declined, answered on the PR
on 2026-09-11, and its re-run discharged by a 20-iteration soak at
`8bec444e50`. Still carrying tridge's live CHANGES_REQUESTED and rmackay9's
unanswered replay-test request.

## What the PR actually does

Not what its description says. On the base branch the on-ground
substitution was **unreachable** for an out-of-range-low sensor:

```cpp
if ((orientation == PITCH_270) && (status == Good)) { ...store... }
else { continue; }              // <- OutOfRangeLow leaves here
...
} else if (onGround && ((imuSampleTime_ms - rngValidMeaTime_ms) > 200)) {
```

The `else if` was only reachable with status `Good` and fewer than three
fresh samples. So `757de98a10` **adds a new fusion path** (synthetic range
on `OutOfRangeLow`) and `a628150687` re-gates it; the PR body describes it
as moving an existing gate. Reached independently by two reviewers and by
reading `git show 4572849674:...Measurements.cpp`.

## SITL A/B (autotest EKF3RangeFinderOnGround, 2026-09-07)

Subtest 1 arms, sits stationary, and walks the baro away at 0.3 m/s for
20 s with `EK3_SRC1_POSZ=2`, `RNGFND1_GNDCLR=0.4`, `RNGFND1_MIN=1.0`.

| Build | EKF height while armed on the ground |
|---|---|
| Branch (`!movedSinceArming` gate) | **-0.01 m** |
| Gate reverted to `onGround` (pre-PR) | **+4.61 m**, follows the baro |

The revert fails the test with `EKF followed the drifting baro on the
ground (z=-4.61m, want<1m)`. 4.6 m of separation against a 1 m bound.

Mechanism for the revert case: `calcFiltBaroOffset()` runs only while the
active height source is not baro (`PosVelFusion.cpp:1337`), so when
`fallback_to_baro` fires the offset freezes and all subsequent drift enters
`hgtMea = baroDataDelayed.hgt - baroHgtOffset`.

Subtests 2 and 3, same run: sensor coming into range on the climb gave
6.5 m true / 6.9 m estimated; sensor never in range (`RNGFND1_MIN=50`) gave
6.4 m true / 5.9 m estimated. Subtest 3 is the dangerous direction - a
pinned estimate would read ~0.4 m.

## Tried and rejected

**`!inFlight` as a second release term.** Proposed as belt-and-braces,
withdrawn before it was written. `AP_NavEKF3/CLAUDE.md:500`: the
fly-forward branch of `detectFlight()` needs GPS ground speed > 5 m/s, so
on a GPS-denied plane `inFlight` never becomes true for the whole flight.
The belt would have been absent exactly on the vehicle class tridge raised
the rename against, and a Copter-only autotest cannot see the difference.

**`optFlowTakeoffDetected` as the rename** (tridge's literal suggestion).
Would have needed a second, near-identical motion latch for the range
finder consumer, since the flag now has two. Renamed to
`movedSinceArming` instead - EKF2 already gates the same substitution on
the same flag (`AP_NavEKF2_Measurements.cpp:99`), so it was never purely
optical flow state.

**A `rngValidMeaTime_ms` freshness gate on the range term** (commit
`234ab3d60a`, answering tridge's "relies on valid rangefinder data").
It is a no-op and should be dropped: `detectFlight()` refreshes
`rngAtStartOfFlight` from `rangeDataNew.rng` on every on-ground cycle
(`VehicleStatus.cpp:423`), so both operands hold the same stale value when
the sensor is quiet, and the substitution itself sets `rngValidMeaTime_ms`
(`Measurements.cpp:109`), so the gate reads "the buffer was written
recently", not "the sensor has data".

## Chosen: get_time_flying_ms() as the independent release

The gyro term is taken on the DAL's **10 Hz filtered** rate
(`AP_DAL_InertialSensor.cpp:68-78`, deliberately independent of
`INS_GYRO_FILTER`), so 0.1 rad/s is 5.7 deg/s of smoothed body rate, and
the range term cannot fire while the substitution runs. That left one
threshold between the filter and a pinned height estimate.

`dal.get_time_flying_ms()` is already recorded in `RFRH` (`AP_DAL.cpp:56`),
so no DAL struct grows and Replay is unaffected. It is driven from the
vehicle's own land detector, so unlike `inFlight` it is set on every
vehicle type - though on Rover, Sub and Tracker `set_likely_flying()` is
just the armed flag, so it reduces to 5 s after arming there. The term only
ever releases the substitution earlier, so it cannot make the estimate
worse than the arming-time gate it replaces.

## Bound chosen, and the objection to it that was refuted (2026-09-07)

The third release term is the height flown since the last on-ground sample,
`(posDownAtTakeoff - stateStruct.position.z) > 1.5f`.

`get_time_flying_ms() > 5000` was tried first and works, but is not the same
thing on every vehicle: Rover, Sub and Tracker set `likely_flying` from the
armed flag, so it reduces to 5s after arming, and `AP_VEHICLE_ENABLED` guards
it in the DAL (`AP_DAL.cpp:56`), leaving it 0 when that is off.

**The circularity objection to `posDownAtTakeoff` was measured and refuted.**
The argument against it was that the substitution corrupts the very height
estimate the bound reads, which is what Rishabh gave for rejecting `inFlight`
on this PR. It does not hold: the estimate lags, it does not freeze. With the
detector disabled entirely a 7.5 m climb still moved the estimate 4.9 m, so
1.5 m is crossed early in any real climb. Measured with the gyro and range
terms made unreachable so this term acted alone, `EK3_SRC1_POSZ=2`,
`RNGFND1_MIN=50`: 6.4 m climbed, 6.5 m estimated. Do not re-propose the
circularity argument without a measurement behind it.

## SITL matrix, autotest EKF3RangeFinderOnGround (2026-09-07)

Four subtests. Numbers are the branch build unless the row says otherwise.

| Subtest | Branch | Release disabled |
|---|---|---|
| 1 armed, stationary, baro drifting 0.3 m/s for 20 s | -0.01 m | n/a (passes either way) |
| 1, gate reverted to `onGround` | - | **+4.61 m**, fails |
| 2 sensor comes into range on the climb | 6.4 true / 6.7 est | passes either way |
| 3 sensor never in range, `SRC1_POSZ=2` | 6.4 true / 6.5 est | **7.5 true / 4.9 est**, fails |
| 4 terrain path, `SRC1_POSZ=1`, sensor short throughout | TOfs floor **0.0 m** | TOfs floor **-10.7 m**, fails |

Subtest 4 answers the coverage gap #33585 left behind. Its first version
asserted peak `XKF5.HAGL > 5 m` and was **not** coverage - it passed on both
builds. HAGL is `terrainState - position.z` and peaks before the damage: the
substitution walks `terrainState` down to stay consistent with a range that
never changes, and HAGL only sags afterwards. The floor of `TOfs` is the
statistic that moves. Recorded because the same trap catches any assertion
written from a mental model of the failure rather than from its mechanism.

Subtest 3's separation is real but narrower than subtest 1's, and it grows
with climb length rather than sitting at zero, because GPS and the IMU keep
pulling the estimate along even while the range observation is constant.

## Post-squash review round (2026-09-07)

Two defects found in the review responses themselves, both in code already
called verified once:

- **The height term was sign-inverted for ArduSub.** `(posDownAtTakeoff -
  position.z) > 1.5f` tests "moved up"; a Sub moves away from the surface by
  increasing depth, and `detectFlight()` twenty lines above already carries an
  `APM_BUILD_ArduSub` branch for exactly this. Sub takes the non fly-forward
  path and sets `likely_flying` from the armed flag, so the gyro term was the
  only survivor there. Fixed.
- **The autotest's climb bound was a fraction of the climb achieved.** A
  vehicle flying a lagging estimate over-throttles, so a broken build widened
  its own allowance; the margin was scale-invariant at 1.39x against ~0.6m of
  run-to-run spread. Now bounded by the climb commanded.

**The GPS-denied objection, measured.** A reviewer argued the circularity
refutation was confounded, because `EK3_SRC1_VELZ` defaults to GPS
(`AP_NavEKF_Source.cpp:53`) and GPS velD was moving the height state
throughout. The prediction was that with the range finder as the only vertical
observation the state would freeze and all three release terms would be dead.
Measured in the indoor config (optical flow for XY, range finder for Z, no GPS
- `configure_EKFs_to_use_optical_flow_instead_of_GPS()` already sets
`EK3_SRC1_VELZ=0`): the estimate tracked, 10.3m flown against 10.2m estimated.
The IMU keeps driving `position.z` against a constant height observation, so
it lags harder without velD but does not freeze. The strong form is not
reproduced; the direction was right, and the config is now a permanent leg.

Also corrected from the earlier record: `find_instance()`
(`AP_RangeFinder.cpp:750-760`) returns the first downward backend **whose
status is Good**, falling back to the first downward backend. So with one Good
and one out-of-range sensor, `rngOnGnd` is taken from the *Good* sensor and
written as the other one's measurement, then corrected with the wrong body
offset. Defect 1 below is worse than first recorded.

Sampling note for anyone repeating these runs: Copter streams
`LOCAL_POSITION_NED` at 5Hz, which lags the truth sample by most of a metre in
a 2.5m/s climb. At 20Hz the same leg moved from 6.4/5.9 to 6.4/6.5.

## Final state (2026-09-07)

Squashed twice, each time verified with an empty `git diff` against a
pre-squash branch plus a `git range-diff` to confirm no fixup landed in a
neighbouring commit (the flat diff stays empty when it does, so the range-diff
is the check that matters). Final history, `a628150687..28cbfe4adf`:

    1fd080eb62  scope the range measurement to the sensor loop
    4b9e0bd25f  run the takeoff detector once per filter update
    e2d3fd727c  state the range term's data requirement
    318fc4bc0e  name the movement detector for what it measures
    bf646cdf78  bound the movement detector by height flown
    14334135e7  AP_NavEKF: say what bit 10 of the filter status now means
    28cbfe4adf  autotest: cover the range finder on-ground assumption

The Sub sign fix and the autotest tightening were folded into `bf646cdf78` and
`28cbfe4adf` respectively, so they no longer exist as separate commits.

Final leg numbers on the squashed branch: -0.01 m armed and stationary;
6.3/6.5 m coming into range; 6.4/6.5 m never in range; terrain offset 0.0 m;
10.3/10.5 m indoor. The indoor leg measures a 10 m climb rather than 6 m
because the lag without a vertical velocity source is roughly fixed in metres,
so a longer climb buys margin without weakening the assertion - at 6 m it was
1.1 m of error against a 1.5 m bound, which is inside the observed run-to-run
spread.

Three commit messages were corrected during review for claiming more than was
measured: a fall-through that could not happen, a freshness gate that changes
nothing, and "the estimate lags rather than freezes" stated as a general
property when it had only been measured with GPS aiding present. All three
were self-inflicted and all three were caught by running something rather than
by re-reading the code.

## Open defects, in the original two commits

1. **Dual range finder.** The loop writes the shared `rangeDataNew` and
   pushes per sensor. A sensor reading `Good` at 2.0 m and a second still
   `OutOfRangeLow` both push, so the synthetic `rngOnGnd` can overwrite a
   real climbing value. `rngOnGnd` comes from
   `ground_clearance_orient()` -> `find_instance()`, the **first** downward
   backend (`AP_RangeFinder.cpp:808-815`), and the body-offset correction
   at `PosVelFusion.cpp:1234-1240` then applies sensor 1's geometry to
   sensor 0's clearance. Fixing it needs per-instance clearance, which is
   not DAL-recorded: `log_RRNH` carries one global `ground_clearance` and
   `log_RRNI` has only `PX,PY,PZ,Dist,Orient,Status,I`. Growing `RRNI` is
   forbidden (old logs misparse), so this needs a new DAL message.
2. **Mid-air disarm and re-arm.** `onGround` clears the latch and
   `timeAtArming_ms` resets, so the substitution is live for >= 1 s after a
   re-arm. Backends that clamp a lost return to 0 classify as
   `OutOfRangeLow` (`AP_RangeFinder_Backend.cpp:72-81`), so that status is
   not exotic in flight. Impossible on the base branch.
3. **Gyro term sampled ~40x more often**, having moved from flow rate to
   `controlFilterModes()`. More exposure to a vibration spike latching
   while still on the deck. SITL models no gyro noise
   (`SIM_GYR1_RND` and `SIM_VIB_MOT_MAX` both default 0), so no autotest
   can see this - it needs a real log, windowed arm to +10 s, computing
   `max(|Gyr|)` of the 3-vector.
4. **Fixed wing gains almost nothing.** The fly-forward branch also sets
   `onGround = false` at arming, so a plane's latch trips on ground-roll
   gyro at arming+1s, close to base behaviour.

## Coverage not claimed

Copter only - says nothing about the fly-forward branch of
`detectFlight()`. No coverage of premature release from vibration (see 3).
No real-vehicle data.

## Automated review round, and the head move to `8bec444e50` (2026-09-11)

The dev-call reviewer returned REQUEST CHANGES at `28cbfe4adf` on 2026-09-07:
one finding it called safety-critical, two autotest findings, and a handful of
smaller items. Triage: **1 refuted, 3 fixed, 2 declined.** Head is now
`8bec444e50` on `rishabsingh3003/ek3_gnd_clear`.

### Refuted - the "no escape from a false hold" finding

The argument: with `EK3_SRC1_POSZ=2` and a persistently `OutOfRangeLow`
sensor, all three release terms are simultaneously dead - gyro below 0.1
rad/s by assumption, the range term pinned by the substitution itself, and
`movedVertically` circular because `stateStruct.position.z` is driven by the
substituted measurement. It concluded the PR removes master's
`lostRngHgt` -> baro rescue with nothing to replace it, and proposed
`dal.get_time_flying_ms() > 5000` as a fourth term.

Both halves are already answered above, by measurement rather than by
argument:

- The circularity is the same claim recorded under "The GPS-denied
  objection, measured", where a reviewer predicted the state would freeze
  with the range finder as the only vertical observation. Measured in the
  indoor config: **10.3 m flown, 10.2 m estimated**. The IMU keeps driving
  `position.z` against a constant height observation, so it lags harder
  without velD but does not freeze.
- `get_time_flying_ms() > 5000` is the term recorded under "Bound chosen"
  as tried first, working, and rejected: Rover, Sub and Tracker set
  `likely_flying` from the armed flag so it degenerates to arming+5 s, and
  `AP_VEHICLE_ENABLED` guards it in the DAL.

The mechanism half of the finding is correct and was already known - the
substitution does refresh `rngValidMeaTime_ms` (`Measurements.cpp:109`),
which is why the freshness gate on the range term is recorded above as a
no-op. What does not follow is that nothing releases.

No code change. Posted to the PR on 2026-09-11 at 12:15Z, taking the findings
in turn; the reply gives the indoor leg as 10.3 m climbed against 10.5 m
estimated, which is the squashed-branch figure from "Final state" rather than
the 10.2 m recorded above at the pre-squash head. Both are 5 Hz numbers and
both are superseded by the soak below.

### Fixed - the autotest was measuring three of its five legs at 5 Hz

`reboot_sitl()` calls `initialise_after_reboot_sitl()`, which calls
`set_streamrate(self.sitl_streamrate())`, and Copter's `sitl_streamrate()`
returns 5. The `set_message_rate_hz('LOCAL_POSITION_NED', 20)` was applied
once after the first reboot only. The reboots sit *inside* legs 3, 4 and 5,
after their `start_subtest` banners, so those three legs flew at 5 Hz.

This is a finding about the measurements in this file, not just about the
test. The "Sampling note" above records that at 5 Hz the never-in-range leg
read 6.4/5.9 and at 20 Hz it read 6.4/6.5 - but that leg is leg 3, which the
structure above says was running at 5 Hz. The two cannot both be true of the
same tree. **The recorded numbers for legs 3, 4 and 5 should be treated as
of uncertain provenance until re-run at `8bec444e50`**, which now restores
the rate after every reboot. Leg 4 is the least affected: its statistic is
the `TOfs` floor read from the dataflash log, not from a streamed message.

Also fixed: leg 5 took `reboot_sitl()`'s default 1 m `startup_location_dist_max`
while following the longest climb in the test, where the other two
uncontrolled-XY legs allow 2 m.

### Fixed - the range term did not carry the Sub sign split

The height term beside it splits on `APM_BUILD_ArduSub` (recorded above as a
post-squash fix); the range term kept the copter sense for every vehicle.
`detectFlight()` twenty lines up tests `(rng - rngAtStartOfFlight) < -0.5f`
on Sub because a Sub moving away from the surface closes the range to the
bottom. Both terms now match that convention. By inspection only - there is
no Sub job in the CI matrix.

### Declined

- **Dead initialiser `float range_distance = 0.0f;`.** Every path reaching
  the store assigns it, but the house rule requires explicit initialisation
  of stack locals, so it stays.
- **Master's `onGround` fallback deletion, the disarmed-substitution note,
  and the landing half.** All three are accurate and all three are already
  in "Open defects" or the PR body; they are description work, not code.

### Owed - discharged 2026-09-11

Re-run the five-leg set at `8bec444e50` and replace the leg numbers above
with 20 Hz figures throughout. Until then the branch carries a test whose
sampling changed, which is exactly the kind of change that moves a margin
without moving a mechanism.

Done, as a 20-iteration soak: see "Soak at `8bec444e50`" below. Following the
repo's own rule, the numbers above keep their values and the head they were
taken at; the soak is a separate measurement, not a correction of them. It
does resolve the provenance question this section raised - leg 3 at 20 Hz
reads 6.4/6.6, consistent with the 6.4/6.5 in "Sampling note" and not with
the 6.4/5.9 of the 5 Hz set.

## Soak at `8bec444e50` (2026-09-11)

20 iterations of `Copter.EKF3RangeFinderOnGround`, 19 passed. This is the set
the "Owed" section above asked for: the first head at which the test holds its
20 Hz `LOCAL_POSITION_NED` rate across all four reboots, so all five legs are
sampled at the same rate for the first time. Error is estimate minus truth;
the bound is a quarter of the climb commanded.

| leg | error over 19 passing runs | fails at |
|---|---|---|
| 1 armed and stationary, baro drifting 0.3 m/s | -0.01 m, every run | 1 m |
| 2 sensor comes into range on the climb | -0.4 to -0.5 m | 1.5 m |
| 3 sensor never in range | +0.1 to +0.3 m | 1.5 m |
| 4 terrain path, baro as the height source | 0.0 m, every run | -2 m |
| 5 indoor, no vertical velocity source | -0.3 to +0.7 m | 2.5 m |

Leg 5 is the leg the refuted finding turns on. Worst case 0.7 m of error
against a 10.3 m climb, where a pinned estimate would read near 0 - four times
the failure bound away, which is the same conclusion the 10.3/10.2 measurement
reached at the pre-squash head and the 10.3/10.5 one reached after the squash.
Three measurements, three heads, one conclusion.

Leg 2's -0.4 to -0.5 m is systematic rather than spread: the estimate lags the
truth by about half a metre through the climb in every one of the 19 runs. It
is the largest error in the test and it sits in the leg that passes either way.
Worth knowing that leg 2 was **never** affected by the stream rate - it lies
between the first and second reboots - so the movement between the 5 Hz set and
this one is not all attributable to the rate fix. Some of it is run-to-run
spread, which is what motivated running 20 rather than 1.

`soak.sh` in this directory runs the set and prints the per-leg table. One
iteration is about 11 s of wall clock for 10.3 minutes of sim time.

### The one failure was the harness, not the test

Iteration 17 failed at `arducopter.py:15376`, the reboot before leg 3:
`reboot_sitl()` -> `detect_and_handle_reboot()` raised "Did not detect reboot"
after `get_parameter(STAT_BOOTCNT)` returned None. SITL had restarted and
accepted the connection; the parameter fetch stalled, and the sim clock jumped
from 3.2 to 268 minutes while the harness waited. No position assertion and no
EKF assertion was involved.

This is **not** the flake the automated round predicted. That one was leg 5
taking `reboot_sitl()`'s 1 m startup-location default after the longest climb,
it is fixed in code at `8bec444e50`, and it did not recur in 20 runs. What the
soak found instead is that four reboots give this test about four times a
normal test's exposure to a reconnect stall - a property of the harness, not of
anything this PR changes. One observation in 20; no rate attached to it.

The round asked for roughly 100 iterations before merge. 20 were run.

## Posted (2026-09-11)

- 12:15Z, comment answering the automated round: headline finding disputed, the
  two test findings reported fixed, the `get_time_flying_ms()` alternative
  declined.
- 18:15Z, PR description patched via `gh api -X PATCH repos/.../pulls/32232`
  (`gh pr edit` still fails against this repo on the deprecated projectCards
  field): testing table restated from the soak, and the three accepted points
  added to the known-issues list.
- 18:2xZ, comment with the soak figures and the reboot-stall failure.

The "Declined" triage above records master's `onGround` fallback deletion, the
disarmed substitution and the landing half as "already in Open defects or the
PR body". They were in neither - the Open defects list has the dual range
finder, the mid-air re-arm, the gyro sample rate and the fixed-wing case, and
the PR body had the same four. They are now in the PR body, which is what the
12:15Z comment promised.

A worktree is left at `../pr-32232`, detached at `8bec444e50` and built, so the
next round does not pay for the clone and submodules again.

## Still open after this round

- The soak is a fifth of what the round asked for.
- @rmackay9's 2026-02-26 replay-test request is unanswered. The subtest 4 row
  above shows a -10.7 m terrain-offset delta with the release disabled, so "no
  impact on baro vehicles" is not self-evident.
- @tridge's 2026-03-23 CHANGES_REQUESTED is still live: two of its three points
  are addressed, the `optFlowTakeoffDetected` rename was answered by going the
  other way.
- The four defects under "Open defects" are untouched.

## EK3_RNG_USE_HGT and the baro offset: measured, and moved to its own PR (2026-09-18)

Answers the 2026-09-12 review's ISSUE (the substitution enables the
EK3_RNG_USE_HGT switch for an out-of-range-low sensor). Tier 2, SITL.

On Copter the range finder is the height source only while
`is_taking_off() || is_landing()` (`set_terrain_hgt_stable()`), so an
ALT_HOLD takeoff (PILOT_TKO_ALT_M 0) switches back to baro at liftoff, still
in ground effect. With SIM_BARO_GEFF_M 3, EK3_RNG_USE_HGT 50, RNGFND1_MIN
0.05: EKF height +2.50 m above 5 m at `8bec444e50`, +3.13 m with SIM_BARO_RND
0.2. Master with the same sensor: +0.02 m (never fresh on the ground). Master
with RNGFND1_MIN 0 (reads Good on the ground): +2.49 m. So the mechanism is
master's; #32232 widens it to out-of-range-low sensors. The fix went to its
own PR (branch `pr-baro-offset-gnd-effect`), not onto this branch.

Variants measured on this branch (6 scenarios, one run each): no fix (N),
freeze offset + skip reset (A), dead zone on negative offset error (B),
offset floored at its value when the flag rose (C). ALT_HOLD takeoff with
ground effect: N +2.50, A/B/C 0.00. With SIM_BARO_RND 0.2 and a 10 s armed
wait: N +3.13, A -0.01, B -0.07, C -0.01. B's ratchet on noise is the
mechanism both reviewers derived (modelled +0.17 m at sigma 0.1 over 10 s).
A was chosen: stateless, no ratchet, and C needs a floor reset wherever
the offset is reset (#32768 re-inits it at arming).

The first write-up said the vehicle "flew 2.5 m above its EKF height". The
sign was wrong: the EKF read high, the vehicle flew below it.

### The pinned climb is carried into the flight

POSZ=RANGEFINDER, RNGFND1_MIN 50 / MAX 60 (never in range), ALT_HOLD at
throttle 1800 to 10 m true, 10 s hover. Mean EKF - truth above 5 m at
`8bec444e50`: -1.48, -1.44 (SIM_BARO_RND 0.3), -1.39 (baro drift 0.01 m/s
over a 30 s armed wait). The lag between the pinned height and the climb
before the detector releases goes into the baro offset and the fallback to
baro keeps it. Leg 3 measures the climb after the release and cannot see it.
Every offset variant above leaves it (A -1.19 to -1.28, B/C -1.41 to -1.53).
Added to the PR's known issues; not fixed.

## 2026-10-30: two-sensor substitution fixed, XKF5 core filter, re-measured known issues

The AP-Review round at `5e0c45cf62` raised one new should-fix, kept the
XKF5 core filter open, and asked for the description to catch up. Three
commits on top of `5e0c45cf62`, none folded into an existing one:

    b14b1ab127  AP_NavEKF3: substitute the on-ground range only when no sensor is good
    2d4dc2e3e5  autotest: cover a second range finder still out of range low
    158e8386a3  autotest: read the terrain offset from whichever core is primary

### Two downward range finders - verified, fixed

The finding holds. Both sensors push into the one `storedRange`, and
`ekf_ring_buffer::recall()` keeps the newest sample due, so with sensor 0
Good and sensor 1 OutOfRangeLow the substitute pushed after the real
reading won. XKF5.rng shows it directly at head: it alternates between
the real range and 0.40 m (the substitute) through the first 2 m of a
climb, while RFND[0] reads the real height. `rangeDataNew` also ends on
the substitute, so the latch's range term cannot fire and only the 1.5 m
height term releases it.

This is the first half of "Open defects" item 1 above. The fix answers
that half without per-instance clearance: `b14b1ab127` pre-scans the two
downward backends and substitutes only when none is Good. It reads only
RRNI status and orientation, which the DAL already logs. The other half
stands: when both are short, `find_instance()` falls back to the first
downward backend, so both buffers get sensor 0's GNDCLR.

SITL, range finder height, RNGFND1_MIN 0, RNGFND2_MIN 5, GNDCLR 0.4 on
both, ALT_HOLD at throttle 1800 (head binary md5 507ed953..., fix
989e7f5d...):

| | latch set at (true) | worst EKF-truth | at 3 m of climb (true/est) |
|---|---|---|---|
| head, 2 runs | 2.75 m, 2.75 m | -1.00, -1.07 m | 3.5/2.4, 3.7/2.5 m |
| fix, 2 runs | 0.65 m, 0.52 m | -0.55, -0.55 m | 3.5/3.1, 3.3/2.9 m |

The bot's 2.5 m lag was not reproduced: its exact harness is not known,
and this one peaks at about 1.1 m. About 0.4 m of every error figure here
is the test's GNDCLR (see the leg 2 note below). The new leg sits before
the indoor leg, measures `assert_ekf_height_tracks_climb(3)` (bound 0.75
m) and fails on head both times, passes on the fix both times. A 4 m climb
was tried first and did not separate: head read 0.9 and 1.1 m of error
against a 1.0 m bound. `EK3_SRC1_VELZ` 0 made no material difference
(head worst -1.16 m), so the leg keeps the GPS vertical velocity.

### XKF5 core filter - verified, fixed

`Log_Write_XKF5()` returns for any core but the primary, and C is
`DAL_CORE(core_index)`, so `if m.C != 0: continue` dropped every record
after a lane switch. In a normal run every XKF5 record is C 0 (counts
equal XKF4's C 0 count in all eight logs). With a throwaway
`EK3_PRIMARY 1` in the terrain leg the old helper failed "No XKF5
messages in the log"; without the filter it read the C 1 records and
passed. The throwaway was not committed.

### Replay

The fix reads only DAL-logged state, so a fixed-firmware log replays
exactly. Each leg of the test was recorded with LOG_REPLAY 1 (throwaway)
on both builds and replayed with both Replay builds:

- one downward sensor (legs 1-4 and indoor): 0 mismatched fields with
  either Replay, both ways (about 13k EKF3 records per leg);
- two-sensor leg recorded on head: head Replay exact, fix Replay differs
  (XKF1.PD by up to 0.76 m);
- two-sensor leg recorded on the fix: fix Replay exact, head Replay
  differs (XKF1.PD by up to 0.91 m).

So Replay output changes only for a pre-fix log with two downward range
finders, one Good and one short, before the latch set.

For rmackay9's question, measured locally rather than taken from the bot:
the six `Copter.Replay` flights flown on a merge-base build (`e204ca77a8`
EKF libraries, md5 9c5e4e73...) and replayed with the fix Replay. No
difference in any XKF0-3, XKFA, XKFD, XKFS, XKQ, XKV1/2 or XKY0/1 field.
XKF4.SS differs in all six (bit 10; 2 records only in the flow flight,
which already set it from flow). The GPS flight (POSZ baro, analog range
finder MIN 0.2 reading OutOfRangeLow on the ground) also differs in XKF5:
TOfs and HAGL by up to 0.09 m, rng 0.17 m, RI 0.09 m, Herr 0.41 m, and SS
bit 6. The bot reported 0.07 m for the same flight. The merge-base Replay
reproduces all six exactly. `test.Copter.Replay` passes at `158e8386a3`.

No real-log replay of this PR exists in this archive (REPLAY_LOGS.md
lists it as autotest-found), so the description quotes only these SITL
flights.

### Known issues re-measured with #34432 merged

`bb615f0f93` and `66c8985079` (#34432) are ancestors of the merge-base.

- EK3_RNG_USE_HGT with an out-of-range-low sensor (RNGFND1_MIN 0.05,
  SIM_BARO_GEFF_M 3, ALT_HOLD takeoff): -0.16 m worst to 5 m, +0.03 m
  mean above, identical to `BaroGroundEffectRangefinderSwitch`. The 2.5 m
  in the description was pre-#34432 and is now historical.
- Pinned climb (POSZ range finder, MIN 50, throttle 1800 to 10 m, 10 s
  hover): -1.71, -1.61, -1.55 m mean above 5 m at the fix; merge-base
  +0.07 m. Larger than the 1.39-1.48 m (variant A predicted 1.19-1.28 m)
  of 2026-09-18, but that harness was not kept, so this is not evidence
  of a trend. GNDCLR is the default 0.1 against SITL's 0 m reading.
- Baro drift on a stationary baro-height vehicle (POSZ baro, MIN 1.0,
  0.3 m/s drift for 20 s armed): latch released 11.0, 10.4, 10.4 s after
  arming with SIM.Alt unchanged; HAGL 0.4 -> 1.3 at release -> 4.6-4.7 m.
  Merge-base: no latch, HAGL 0.4 -> 5.2 m. So the PR ends its hold early
  there rather than doing worse than master. Matches the bot (10.29 s,
  1.13 -> 6.09 m). Listed in the description; no test leg added.

### Leg 2's half-metre is an offset, not a lag

The 2026-09-11 soak called leg 2's -0.4 to -0.5 m a systematic lag. It is
mostly the test's ground clearance: RNGFND1_GNDCLR is 0.4 m and SITL's
range finder reads 0.00 m on the ground, so the on-ground reading is
clamped to 0.4 m and the estimate sits about 0.4 m low once the sensor is
in range. In a leg 2 log the error is -0.35 to -0.47 m through the climb,
hover and descent and still -0.40 m sitting on the ground after landing.
The description is corrected; the test is unchanged.

### Bit 10 reaches MAVLink gimbals as GPS_GLITCH

`send_autopilot_state_for_gimbal_device()` forwards the low 16 filter
status bits raw into `estimator_status`, typed `ESTIMATOR_STATUS_FLAGS`,
where 1024 is `ESTIMATOR_GPS_GLITCH` (and 2048, bit 11 takeoff expected,
is `ESTIMATOR_ACCEL_ERROR`). With this PR every EKF3 vehicle sets bit 10
from its first movement to disarm. No in-tree consumer reads it (the SITL
gimbal checks ATTITUDE and the position flags only). The mapping is
GCS_Common's, pre-existing for bit 11; recorded in the description, not
changed here.

### Gate

`pr_review.py checks 32232`: one note, the 92-character subject of
rishabsingh3003's `ca7a80adc7`, predating this round.
`check_branch_conventions.py --base-branch e204ca77a8`: all passed.
Built copter, plane, sub, `replay` (sitl --debug --disable-scripting) and
`tool/AP_DAL_Standalone` (--no-gcs) at `158e8386a3`.

Pushed to rishabsingh3003 5e0c45cf62 -> 158e8386a3 (fast-forward from
r1030/32232).

## 2026-11-12: with #35105 (tier 3, derived from the source, not measured)

Under #35105 (rmackay9, head `3993abc2e6`) an armed Copter its land
detector calls landed is `onGround`, so `movedSinceArming` clears at
LAND_COMPLETE and the out-of-range-low substitution is live again after
touchdown. That should keep `gndOffsetValid` through the landing #35105
alone fails (range finder out of range low on the ground, LAND at
+4.4 s in SITL on 2026-11-11). It also stays live through a whole THROW
wait. Not run; the leg is open in `../35105/README.md`.

## 2026-12-14: rebased onto master (maintainer edit)

Master `a74db4b1e6` broke two things:

- #35524's test registrations sit where this PR registers
  EKF3RangeFinderOnGround: a union in `Tools/autotest/arducopter.py`.
- #35077 (merged 2026-11-15) added `flowRngBelowAltMin = takeOffDetected &&
  ...` to `FuseOptFlow()`. "name the movement detector for what it
  measures" renames `takeOffDetected` to `movedSinceArming`, so the rebased
  branch did not compile. That commit now renames the new use too, the same
  line the SFD beta carries.

14 commits. The tree equals master merged with the old head apart from
those two places. SITL (tier 2): every commit builds (Copter); Copter,
plane and Replay at the head; EKF3RangeFinderOnGround, OpticalFlowFocusAlt,
EK3YawAlignEachTakeoff, OpticalFlow and RangeFinder pass. Pushed to
rishabsingh3003's branch as a maintainer edit, `158e8386a3` -> `12facc9889`
(force). No comment posted on the PR. Record of the pass:
`Tools/SFD/PR_STATUS.md` in the SFD beta, "2026-12-14".
