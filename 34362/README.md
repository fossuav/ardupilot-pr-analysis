# PR #34362 - AP_GroundEffect: stop touchdown_expected latching in cruise

Analysis archive for [ArduPilot/ardupilot#34362](https://github.com/ArduPilot/ardupilot/pull/34362).
Branch `groundeffect-touchdown-gate` (andyp1per fork), five commits, head
`c0935b991f`, base master `363235939d`. Opened 2026-09-10. This directory
carried the design and its evidence before the code was written.

Target: master `371990d846` (2026-09-05). The code is #32472, merged
upstream 2026-09-01, so this is a follow-up to a merged PR rather than a
change to one in review. See `../32472/` for that PR's own record; the
bullet about the HAGL path defeating `near_ground` is where this starts.

### Head superseded 2026-09-29: rebased onto master, head `6b01d433b8`

Rebased onto master on 2026-09-29; the GitHub head is now `6b01d433b8`.
Nothing has been re-measured at this head. Every number below keeps the
commit it was taken on, and any head named above is left as written
because it is the code those numbers came from.

## Status (one line)

Two defects in `AP_GroundEffect::update()`, both measured on one flight
(log7, not committed, 2026-09-09); fix proposed, not written; validation
route chosen (Replay for the EKF cost, SITL A/B plus an autotest for the
gate itself); the deadband is sized from data, the latch bound is not.

## The problem

`touchdown_expected` was set for **51 s continuously** while an outdoor
BF_X quad hovered stationary at **17.9 m** above its takeoff altitude, and
for 20.8% of the whole armed flight. In the EKF that opens the
ground-effect baro protection: with `EK3_GND_EFF_DZ=-8` the baro
observation noise is floored at 64 m^2 and the innovation at -0.5 m. On
the lane of that flight with no vertical velocity source the altitude ran
away 5.6 m in 38 s against a flat barometer, with `XKF3.IPD` pinned at
exactly -0.5000 throughout. The cost is recorded in `../32972/` finding 6.

Two independent terms had to be true for 51 s. Both were, for different
reasons, and both look like defects.

### Defect 1: `near_ground` asserts proximity when it means "I do not know"

`AP_GroundEffect.cpp:149-158`. When `ahrs.get_hagl()` fails, the height
falls back to `-pos_d_m - takeoff_alt_m`, which assumes the ground under
the vehicle is at the takeoff elevation. The code correctly distrusts
that beyond `AP_GROUNDEFFECT_TAKEOFF_DRIFT_NE_MAX_M` (20 m) of horizontal
drift - and then converts the distrust into an assertion:

```cpp
near_ground = (drift_ne_m >= AP_GROUNDEFFECT_TAKEOFF_DRIFT_NE_MAX_M)
              || (height_m < _alt_m);
```

Measured: drift was 21.8 m, 1.8 m past the threshold, so `near_ground` was
true unconditionally at 17.9 m. Its own comment ("we cannot assume the
ground beneath us is at the takeoff elevation, so any gentle descent
counts") argues for not trusting `height_m`, which is not the same as
asserting proximity.

`get_hagl()` failed because the rangefinder was out of range high for
101 s continuous (`RNGFND1_MAX=15` on a vehicle that flies well above it)
and the AGL KF then timed out. Note that a terrain-database AGL was valid
and in use for optical flow the entire time; `getHAGL()` simply does not
serve it. That is a separate prospective PR, `../34361/`,
and it is the cheaper root fix - with it, this flight would have taken the
`height_is_agl` branch and never reached the drift fallback.

### Defect 2: `descent_demanded` has no deadband

`AP_GroundEffect.cpp:135`:

```cpp
const bool descent_demanded = d_active && target_climb_rate_ms < 0.0f;
```

with `target_climb_rate_ms = _pos_control->get_vel_desired_U_ms()`.

Measured over the 51 s latch, on `-PSCD.DVD`, which is exactly that
signal: negative in **100.00% of 508 samples**, p50 -0.0000, max -0.0000,
longest continuous run 50.8 s. In a hover the desired vertical velocity
settles to a small **persistently negative** residual and never reaches
zero, and `< 0.0f` reads that as a commanded descent indefinitely.

This is not dither crossing zero. An earlier reading of this flight said
it was, from `CTUN.DCRt`; that is the wrong field (it logs
`get_vel_target_U_ms()`) and it was negative in only 24.1% of samples,
which would not have held the term at all. The correction is recorded in
`../32472/` and in the flight note.

## The proposed change

Written 2026-09-09, see "Implemented" below. Three parts, in descending
order of confidence.

1. **Deadband on `descent_demanded`**, sized from the data above. At
   0.05 m/s, 98.4% of the false samples on this flight stop qualifying,
   while the same flight's real approach ran a desired climb rate of
   -0.504 m/s at p50 and -1.90 at p5 - three orders of magnitude of
   margin. 0.01 m/s already removes 98.2%, so the exact value is not
   delicate; 0.05 is proposed because it is comfortably above any
   plausible numerical residual and comfortably below any commanded
   descent. Constant, not a parameter: a parameter here invites the
   `GNDEFF_ALT` problem recorded in `../32472/`, where a threshold that
   competes with the operating envelope becomes a floor on the useful
   hover band.

2. **Bound the latch when `near_ground` rests on the drift fallback.**
   `takeoff_expected` already has an unconditional
   `AP_GROUNDEFFECT_TAKEOFF_MAX_MS` (5 s) cap for the same reason. A
   touchdown that has not happened within a similar window is not a
   touchdown. Not sized from data - a real touchdown's duration in the
   gate has not been measured, and that measurement should come before
   the constant is chosen.

3. **Do not assert `near_ground` from drift alone.** The most direct fix
   and the one most likely to be argued about, because failing the other
   way costs real ground-effect protection at any landing site more than
   20 m from the takeoff point, which is the case the branch was written
   for. Parts 1 and 2 may make this unnecessary; if they do, leave it
   alone.

Preference: land 1 and 2, measure, and only reach for 3 if the gate still
latches. Part 1 alone would have prevented this flight's latch.

## Validation

The flight is replayable (`LOG_REPLAY=1`), which settles the EKF half
exactly. The gate half is vehicle code and is outside what Replay can
say, so it needs SITL.

- **Replay** the flight through the fixed EKF to show `XKF3.IPD` on the
  flow lane is no longer pinned and the 5.6 m does not accrue. This tests
  the consequence, not the gate: Replay re-feeds the recorded
  `takeoff_expected`/`touchdown_expected` through the DAL (`RFRN`), so a
  vehicle-side fix does not appear in it. **Confirmed 2026-09-09**:
  `log_RFRN` carries `takeoff_expected` and `touchdown_expected` as bits
  (`AP_DAL/LogStructure.h:98-99`) and `AP_DAL::get_touchdown_expected()`
  reads them straight back, so Replay re-feeds the flags the flight
  recorded. Replay can therefore show what the floor cost, and can never
  show the gate fix working. The gate half is SITL only.
- **SITL A/B**: hover at 20 m more than 20 m from the takeoff point with
  no rangefinder in range, and log `XKF4.SS` bit 12. Before: set. After:
  clear. Then repeat with a real descent to confirm the gate still arms
  when it should.
- **Autotest**: the second half of that A/B is the test worth keeping. It
  must be demonstrated to fail on unfixed code - `../32472/` records
  `BaroGroundEffectAtTakeoff` as a test that arms in ALT_HOLD at idle and
  therefore tests the anchor against a glitch rather than a takeoff, and
  `../32972/` records a whole class of tests that discriminate nothing.

## Implemented 2026-09-09

All three parts, on `SmallFastDrone-4.7.1-beta` over base `fd37f6f5fa`:

| part | commit |
|---|---|
| 1 deadband | `a18992efe3` |
| 2 latch bound | `6ae889d8a0` |
| 3 drift rule | `0b1c1124b8` |

The preference recorded above was to land 1 and 2 and only reach for 3 if
the gate still latched. Part 3 was landed anyway: the rule is wrong on its
own terms whether or not the earlier parts mask it, and it is a separate
commit so it can be reverted alone. Part 1 alone does clear this flight's
latch, as predicted.

### Part 2: the constant, now measured

This file asked for the measurement before the constant was chosen. It
was the right call, because the answer refutes the "similar window"
reasoning that suggested copying the 5 s takeoff cap.

The legitimate window is `GNDEFF_ALT` divided by the landing descent
rate. Takeoff altitude does not enter it. Measured in SITL 2026-09-09 on
the branch, longest single `XKF4.SS` bit 12 episode across a LAND to
disarm:

| `GNDEFF_ALT` | `LAND_SPD_MS` | takeoff alt | longest episode |
|---|---|---|---|
| 1 | 0.5 (default) | 15 m | 3.60 s |
| 5 | 0.5 | 15 m | 11.60 s |
| 10 | 0.5 | 15 m | 21.60 s |
| 10 | 0.5 | 30 m | 21.50 s |
| 5 | 0.3 | 15 m | 18.70 s |
| 10 | 0.3 | 15 m | **35.20 s** |
| 10 | 2.0 | 15 m | 1.30 s |

15 m and 30 m give 21.60 s and 21.50 s, which is what says the takeoff
altitude is not a term. 35.20 s is the worst case at the documented
extremes of both parameters (`GNDEFF_ALT` range -1 to 10, `LAND_SPD_MS`
range 0.3 to 2).

So a 5 s cap would have cut the *default* `GNDEFF_ALT=5` landing in half.
The constant chosen is `AP_GROUNDEFFECT_TOUCHDOWN_MAX_MS` = 60 s. Re-run
with it in, the 35.20 s case measures 35.20 s unchanged, so it cuts
nothing legitimate.

**Say plainly what this part does not do.** 60 s would not have fired on
the 51 s hover that motivated the work. It bounds a latch that would
otherwise hold for the rest of the flight; it is not what closes the
observed case. Part 1 is. A pure wall-clock bound cannot separate the two
cases, because at 35.2 s of legitimate window and an unbounded
pathological one there is no value that is both tight enough to catch a
51 s hover and loose enough to spare a slow approach. That is a limit of
the design, not of the constant.

### Part 1: margin, stated against the right thing

The 98.4% / 98.2% / -0.504 / -1.90 figures above stand as measured. One
clarification: the "three orders of magnitude of margin" compares the
real approach to the hover residual (p50 -0.0000 m/s). Against the 0.05
m/s deadband itself the margin is one order of magnitude, and that is
what the code comment claims.

The deadband also shortens the gate on ordinary landings near the takeoff
point, which was not anticipated here. On `TouchdownGroundEffectAlt`,
where drift stays under 20 m so part 3 is inert and the durations are far
under part 2's cap, the whole difference is part 1:

| leg | base `fd37f6f5fa` | branch |
|---|---|---|
| `GNDEFF_ALT=1`, land from 3 m | 6.90 s | 3.60 s |
| `GNDEFF_ALT=5`, land from 3 m | 12.80 s | 7.90 s |

The gate was being held open through the hover-residual part of the
approach as well, not only in cruise.

### Part 3: the cost, measured

The trade this file flagged is real and is now a number rather than a
worry. 30 m from the takeoff point with no rangefinder, landing:

| | gate open |
|---|---|
| base `fd37f6f5fa` | 9.60 s |
| branch | 0.00 s |

That is the ground-effect protection a baro-only vehicle loses when it
lands more than 20 m from where it lifted off. Anything with a
rangefinder or terrain coverage takes the `height_is_agl` branch and
never reaches the drift rule - which is why
`../34361/` is the root fix and was landed alongside.

### Autotests

Both demonstrated failing on base `fd37f6f5fa` with the tests present,
2026-09-09.

- `TouchdownGroundEffectCruise` (new). Leg 1 flies the repro: hover 20 m
  up, 30 m out, no rangefinder, force-disarm in the air so no landing
  contaminates the measurement. Base 16.80 s of gate, including one
  continuous 13.00 s episode; branch 0.00 s. Leg 2 flies a real landing at
  the same 30 m with a rangefinder fitted, and requires the gate to arm -
  3.50 s on the branch. Leg 2 is the guard against an over-tight fix: a
  change that simply never arms the gate passes leg 1 and fails leg 2.
- `TouchdownGroundEffectAlt` far-from-takeoff leg (rewritten). It
  asserted the old rule, that dropping the gate lengthens the window.
  Now asserts the gate stays shut without a true AGL. Base 13.30 s,
  branch 0.00 s.

### Still outstanding

- The Replay of the flight through the fixed EKF, to show `XKF3.IPD` on
  the flow lane is no longer pinned and the 5.6 m does not accrue. The
  gate half is settled by SITL above; this is the EKF-side consequence,
  and it is the one number this file still owes `../32972/` finding 6.
- No PR opened.

## What is here

```
34362/
  README.md    <- this file
```

No logs or plots here yet. The code is on `SmallFastDrone-4.7.1-beta`
(`a18992efe3`, `6ae889d8a0`, `0b1c1124b8`) with its autotests in
`Tools/autotest/arducopter.py`.

## Related

- `../32472/` - the merged PR this follows up, and the bullet that
  anticipated this failure and marked it not observed.
- `../32972/` finding 6 - the EKF-side cost, measured on the same flight.
- `../34361/` - the root fix for why `get_hagl()`
  failed here.

## Round of 2026-09-30 (AP-Review at 6b01d433b8), fixed 2026-10-03

On fix/34362 (local, not pushed), over PR head c9edf58b74. SITL (tier 2).

- The 60 s cap cut a slow approach. GNDEFF_ALT 10, WP_SPD_DN 0.1, GUIDED
  descent from 12 m then LAND, range finder fitted: PR head longest
  touchdown_expected episode 60.0 s (ends about 4 m up), with the fix 87.1 s
  and 87.2 s. The fix restarts the window after each 1 m of descent while
  height_m is positive, which bounds the whole window by GNDEFF_ALT.
  Measured on the HAGL path only; the relative-height path is not covered by
  the test.
- NE resets. 33 m GPS glitch (SIM_GPS1_GLTCH_X 0.0003) the EKF reset onto
  while hovering over the takeoff point, no range finder: PR head 0 s of
  gate on the landing, with the fix 3.7 s and 3.6 s. The takeoff point is
  moved by the reset step. That is wrong for a reset that corrects drift
  built up since takeoff, and nothing distinguishes the two; recorded in the
  commit message.
- Not handled: D resets on the relative-height fallback (in the merged
  #32472 code, not this PR), and an NE reset on a tick with no horizontal
  position.
- All 8 ground-effect autotests pass. Replay cannot A/B this: the touchdown
  flags are vehicle-side and Replay reads them from the log.

## For the description: what the drift gate does not cover (2026-10-03)

How "more than 20 m from launch" is measured: AP_GroundEffect latches the AHRS
NE position relative to the EKF origin while landed with no throttle-up, and
drift is the horizontal distance from it, kept consistent across EKF position
resets. It applies only with a horizontal position, i.e. EKF3 `getPosNE()`
true, which is absolute (GPS) or relative (optical flow) aiding, and only if
the launch latch was taken with one.

- Trade-off of this PR: beyond 20 m with no measured height, near_ground is
  now false rather than forced true, so a copter without a range finder that
  lands more than 20 m from launch gets no ground effect compensation at
  touchdown. The terrain database was considered to restore it (#34361) and
  rejected: ~10 m relative error at 90% is too coarse at ground effect heights.
- Baro-only copter: EKF3 runs AID_NONE, `getPosNE()` is false, so the drift
  gate is never used. near_ground is the height since takeoff below GNDEFF_ALT,
  assuming flat ground. Unchanged from master.
- Position lost in flight (GPS lost, no flow): after ~7 s of dead reckoning
  the EKF drops to AID_NONE and the vehicle falls into the baro-only path
  however far from launch. Landing on lower ground than launch, near_ground
  may never come on; on higher ground it comes on early. Unchanged from master.
- No position at takeoff (GPS lock arriving in flight): the launch latch is
  invalid, so the baro-only path is used for the whole flight. Unchanged.
- Flow vehicles: drift is measured on flow relative position, which itself
  drifts, so 20 m is approximate on a long flight.

## Pushed 2026-10-03

Force-pushed `c9edf58b74` -> `35ad8c264f` to andyp1per/groundeffect-touchdown-gate.
The 5 pushed commits keep their patches (2 unchanged SHAs, the drift commit
reworded, 2 tests re-parented); new on top: cap restart + test, NE reset
following + test, the GNDEFF_ALT/drift comment follow-up, the registration
re-indent. Tree identical to the pre-squash tip (backup/34362-pre-squash).
Description posted 2026-10-03 (title unchanged), read back and matching.

## 2026-12-09: dev call; height resets, a withheld height, pushed `ada96ee43d`

Head before: `6267fa7255`, from the 2026-12-08 rebase sweep onto master
`9eebb3a8b2`. The rebases since 2026-10-03 are recorded in the SFD beta's
`Tools/SFD/PR_STATUS.md`, not here. Title now "AP_GroundEffect: stop
expecting a touchdown in a hover clear of the ground"; description
rewritten to give the scenario first, then the change.

At the 2026-12-09 dev call peterbarker asked whether the takeoff point
should follow AC_PosControl's reset method (`MoveTarget`/`MoveVehicle`).
Answered in his thread (discussion_r4854976428): the takeoff point records
where the vehicle was, so it moves with the estimate whatever the mode;
under `MoveVehicle` the vehicle then flies back by the reset, and the drift
test sees that real movement.

Changes, SITL only (tier 2); the four flights in the description predate
them:

- Height resets (`f7b2cc8356`, first pushed as `344ab752e6`; test
  `9170849cf9`). Without HAGL the takeoff altitude moves with EKF height
  resets and lane switches, and is latched only from a valid down
  position. `TouchdownGroundEffectHeightReset`: LOITER at 15 m, a 30 m baro
  glitch the EKF rejects and then resets onto, a slow LAND. The flag is on
  1.6-1.7 s in the air, never above 1.02 m; without the change never; a
  mutant that zeroes the height at the reset 28.9 s, up to 14.4 m.
- A withheld height is unknown (`8202f6f30d`, test `2887b93f95`). While the
  EKF withholds its height, the height since takeoff is unknown, not zero,
  so the ground is not assumed near. `TouchdownGroundEffectNoHeight`: both
  baros lost at 15 m, 23 s of commanded descent with no EKF height, the
  flag never on; without the change it is set 14.4 m up.
- Narrowed from a first version that also treated "no takeoff altitude
  latched this flight" as unknown. A helicopter can arm in Stabilize with
  the collective above zero, so `throttle_up` is true from arming, the
  latch never runs, and the gate would have been off for the whole flight;
  master measures from the EKF origin there. Codex found further edges in
  that part every round.
- Named heights: the two touchdown progress references, an array indexed
  by height source in the first version, are the members
  `touchdown_ref_hagl` and `touchdown_ref_since_takeoff`, folded into
  `7946c1d47c`. Proposed and confirmed in aap as STYLE-13.

Pushed `6267fa7255..05e7cea0c2` (fast-forward), then
`05e7cea0c2...18d63c4cf5` (force, the names folded in).

### AP-Review at `05e7cea0c2` and `18d63c4cf5`: the height step after an outage

Should-fix, raised at both heads: the step was measured from the last
height the EKF gave, so a reset that ends a height outage also took out
any climb or descent made during it. Fixed in `f7b2cc8356`. The EKF writes
its down position even while it withholds it (`getPosD()` fills the value
and returns validity separately, and AHRS caches both), so the step is now
measured from the previous update's position, given or withheld. That is
how AC_PosControl measures its own: `get_relative_position_NED_origin(
Vector3p&)` writes the raw value whatever its validity, and master's AHRS
no longer has `getLastPosDownReset()`.

`TouchdownGroundEffectHeightOutage` (`ada96ee43d`): both baros off at 15 m
until the EKF times its height out (XKF4 TS bit 2), LAND, and the baros
back at 6 m reading 5 m high (`SIM_BARO_GLITCH`, `SIM_BAR2_GLITCH` 5), so
the EKF height steps 4.6 m.

| build | touchdown_expected after the height returns |
|---|---|
| PR head `18d63c4cf5` | none, fails |
| no D reset handling (scratch variant) | none, fails |
| fix | 1.5-1.6 s in the air, at most 0.98-1.03 m up, four runs |

The other eight ground-effect tests pass on the fix. XKF4 shows the
timeout clear one sample (100 ms) before XKF1 PD shows the reset, so the
test measures the step over the 0.5 s after the height returns.

Codex cold reads, three rounds on the test. Taken: require a height
timeout (TS bit 2), not only a clear SS bit 5; require at least 5 m of
descent through the outage; count touchdown time only after the height
returns, with a height at both ends of each interval and no log gap over
0.3 s; require the disarm record; bring the baros back offset, so that
ignoring the reset fails as well; and remove a duplicate of the test body
left by a bad edit. Rejected: an AHRS switch to DCM with no location
steps the takeoff altitude by the whole height, exactly as it steps
AC_PosControl's target, and Copter only drops to DCM on an EKF3 filter
fault (`always_use_EKF()`); the fixed 2 s wait for the disarm record, which
the sibling no-height test also uses.

Pushed `18d63c4cf5...ada96ee43d` (force): the fix folded into the unflown
`344ab752e6`, now `f7b2cc8356`, with its message reworded, and the test on
top. Tree identical to the pre-squash branch; the reset commit builds on
its own. Description updated with a row for the outage landing and the
reset paragraph corrected.

Not revisited: the bot's note and minors it carries as still open (late
HAGL, the below-launch timeout, an NE reset during a position outage, no
gate beyond 20 m without HAGL).
