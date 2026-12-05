# EKF3: select the lane that runs the source set being asked for

**Correction 2026-10-18:** the PR head is now `44fe0dba8b`, which carries
the 2026-10-03 redesign (the last section, which still says "local, not
pushed"; AP-Review reviewed this head on 2026-10-04). A selection under
`EK3_SRC_OPTIONS` bit 3 latches `sourceSetLane`, which `UpdateFilter()`
uses as the user primary; `EK3_PRIMARY` is never written. The Summary,
Conclusion and Key findings below describe the earlier design at
`0b1f1fb7ff`, which wrote `EK3_PRIMARY` with `set_and_notify()`; read
them as history.

**Open as [#34456](https://github.com/ArduPilot/ardupilot/pull/34456)**,
opened 2026-09-21 from `pr-srcset-selects-lane` at `de049bb620`. Head now
`0b1f1fb7ff` (pushed 2026-09-29, eleven commits, rebased onto master the
same day). Record refreshed 2026-09-29; the review round that produced
this head is "5. Refusing what cannot be done" below.

At `0b1f1fb7ff`: `47c9438136` AP_NavEKF, `f082bc5ef1` + `2f71133d96`
AP_NavEKF3, `2a5d3f1b36` + `242c23708d` AP_AHRS, `5b0d4e87ed` +
`c90f039466` RC_Channel, `d7d74f8b33` + `3254490529` GCS_MAVLink,
`bc1b6a26ed` + `0b1f1fb7ff` autotest. `de049bb620` carried six commits,
the AP_NavEKF one and the first of each pair (then `18e87a0803`,
`67acfbff2e`, `bac551e14e`, `976f42908d`, `0e92100c4f`, `de049bb620`,
renumbered by the rebase).

The paragraph below describes the branch before it was opened and is kept
as written.

Ten commits on `andyp1per/pr-srcset-selects-lane`, which want squashing to
four before the PR is opened: `952292212e` (AP_NavEKF, a public accessor),
`d7d232da5a` + `b3141460e1` (AP_NavEKF3, the behaviour), `869228bb9c` (the
`EK3_PRIMARY` description), `98ec335615` (AP_AHRS), `b4afcc05e7` (RC_Channel),
`68660971d1` (GCS_MAVLink), `7486dc2840` + `48e5f44df7` (autotest),
`76627aedf4` (a comment trim). A master PR: `SRC_PER_CORE` and
`ManualLaneSwitch` are both upstream, confirmed by `git grep` against
`upstream/master`. Numbers below were taken at `48e5f44df7` unless another
commit is named.

## Summary

With `EK3_SRC_OPTIONS` bit 3 (`SRC_PER_CORE`), each core is pinned to the source
set with its own index - `AP_NavEKF_Source::getActiveSourceSet()` returns the
core index and never reads `active_source_set` for cores 0-2. Selecting a source
set therefore reached no core at all, while the RC switch, the Lua binding and
`MAV_CMD_SET_EKF_SOURCE_SET` all reported success and logged
`EK3_SOURCES_SET_TO_*`.

The request now selects the lane that runs that set, **for the operator-driven
callers only** - the RC switch and `MAV_CMD_SET_EKF_SOURCE_SET`. `EK3_PRIMARY` is
set rather than `switchLane()` called, so it goes through the path that already
exists. It is not saved, because a switch selects for this flight and should not
rewrite the boot lane.

Since `0b1f1fb7ff` a selection that cannot move the lane is refused rather
than warned about: no core runs that set, or it is armed without
`EK3_OPTIONS` bit 1. The refusal happens before the DAL event and before
the source set changes, and is returned to the caller: the RC switch does
not print "Using EKF Source Set N" and the MAVLink command answers
`MAV_RESULT_FAILED`. `EK3_PRIMARY` is written with `set_and_notify()`.

Two claims this file made until 2026-09-21 were wrong and are corrected in
section 4: `EK3_PRIMARY` is **not** a preference the filter leans towards while
armed without `ManualLaneSwitch` - it is inert - and lane 0 is **not** the safe
direction for a set with no lane.

## Conclusion

Flown before and after on the same airframe with the same switch action. The
change is small, tested both ways, and has one objection to answer in the PR
description rather than in code.

## Key findings

### 1. The control lied, for four minutes (tier 1, SFD-O4 log11)

A flight flown to test the optical flow lane selected source set 2 three times
(and set 3 once) before arming, and then flew **four minutes entirely on GPS**.
Core 0 held `AID=0` and `PI=0` across all three selections and for all 2320
in-flight samples, with GPS at 26 satellites and HDop 0.55 throughout.

**`XKFS.SS` is the field that settles it** - it logs the source set each core
actually ran, and held 0 and 1 per core for all 3059 samples. Nothing else in the
log contradicted the statustexts.

### 2. After the change (tier 1, SFD-O4 log14, firmware `5adc2ea0`)

```
46.5055  Using EKF Source Set 2
46.5101  EKF3 lane switch 1        <- 4.6 ms later
46.5103  EKF primary changed:1
```

`XKF4.PI` is 1 for all 1240 in-flight samples. Core 1, the relative-aiding flow
lane, then flew the vehicle for 126 s in LOITER with core 0 on GPS alongside as
standby: no aiding stop, no flow velocity reset, no failsafe, `XKF4.SP` peak
0.06. `plots/srcset_lane_before_after.png` is log11 against log14.

It also confirms, in flight, that `EK3_PRIMARY` moves the lane while **armed**.
The parameter's own documentation describes it as a startup and disarmed
preference; the `ManualLaneSwitch` branch of `UpdateFilter()` sits before the
armed check.

### 3. What the flow lane did once it was flying (context, not a claim about this change)

Against GPS the lane held velocity to 0.26 m/s RMS at a 0.94 speed ratio. The
pilot flew out to 40.4 m and landed 1.3 m from the start. The relative position
estimate drifted 1.3 m at 30 s, 2.9 at 61, 5.1 at 91 and **11.4 m at 122 s**,
which is the roughly 6 % speed under-read integrated. That under-read agrees
three ways on this airframe (0.88 forward-axis from log9's flow calibration, 0.92
to 0.98 by height on log11, 0.94 on the lane that flew) and is a sensor
calibration matter, not this PR's.

#### Superseded 2026-09-21 by the log15 calibration

The under-read is now measured per axis on a flight flown for it - log15, 5644
usable samples, 3265 forward and 2352 strafe, range finder Good 99.5 %, mean
height 9.47 m with 4 % near the 15 m cap so no truncation bias:

| axis | flow/ideal | corr | cross-axis | was | fitted |
|---|---|---|---|---|---|
| X (sideways) | 0.97 | 0.99 | 1 % | `FLOW_FXSCALER` -88 | -60 |
| Y (forward) | 0.90 | 0.99 | 3 % | `FLOW_FYSCALER` -148 | -50 |

The sensor-rate check passes on both axes (+1.00 and +0.99, corr 0.99 and 0.98),
so the node's output rate and `FLOW_ORIENT_YAW` are right and no `FLOW_HF_RATEF`
correction is wanted; cross-axis at 1 % and 3 % against a 15 % threshold rules
out a rotated flow frame.

`flow/ideal` is ambiguous between flow scale and height, and both halves are
closed here. A height error scales **both** axes equally, so the seven-point gap
between X and Y can only be flow scale. And the height itself checks out
independently: `dRFND/dt` against GPS-Doppler climb rate gives slope 0.965,
intercept +0.01 m/s, corr 0.993 over 952 samples, with the residual consistent
with the 1 s differentiation baseline attenuating a changing climb rate.

The finding above is left in place because the three numbers in it are what made
the deficit credible before a flight was flown for it, and because the 0.94 it
records is the figure for **this** flight - log14 flew the old scalers. Any
re-measurement of the drift has to be on a flight flown with the fitted values,
which is a different measurement, not a correction of this one.

**Verified on log16**, flown with the fitted values. The flow lane's speed ratio
against GPS is **1.002** (n=493) where log14 on the old scalers read 0.935
(n=507): the systematic under-read is gone. Velocity error RMS reads 0.26 m/s on
log14 and 0.36 on log16, which is not a regression and not comparable - log16 was
flown faster and with more tilt (199 of 493 moving samples near level, against
381 of 446 on log15) - so the ratio is the calibration number and the RMS is not.

The helper reported X cross-axis at 20 % on log16 against 1 % on log15, which
reads as a rotated flow frame and is not one. Each sample is assigned to
whichever body axis its motion dominates, and log16 flew its middle six legs at
34 to 55 degrees off the nose, so those land in one axis' bucket while carrying
most of their motion on the other. Binning the off-axis flow by course relative
to the nose separates it: within 20 degrees of 0, 90 and 180 the leakage is 5-7 %
on **both** flights, and only the 25-65 degree buckets are high. An orientation
error also cannot appear between two sorties twenty minutes apart with nothing
touched. The helper's further suggestions from that fit, FXSCALER -40 and
FYSCALER -65, are chasing two points on a contaminated axis assignment and should
be ignored.

### 4. What the review changed (tier 1b, SITL A/B)

Three defects, two found independently by a cold Codex pass and a whole-diff
reviewer, one by the caller survey.

**A set with no lane moved the lane.** The warning did not `return`, so
`_primary_core` was left holding an index with no core, which `UpdateFilter()`
(`:965`) and `InitialiseFilterBootstrap()` (`:878`) both clamp to **0**. The
earlier claim that this "falls back to lane 0, which is the safe direction" was
reasoning, not measurement, and it was wrong: lane 0 is arbitrary, and reaching
it discards the lane the vehicle was on. Measured by removing the fix and
re-running `EK3_SourceSetSelectsLane`:

```
EKF3 lane switch 1             <- set 2 selected lane 1, correct
EKF3 source set 3 has no lane  <- the warning says nothing happened
EKF3 lane switch 0             <- the lane moved anyway
EK3_PRIMARY = 2                <- naming a core that does not exist
```

The fix returns before the write. The test asserts `EK3_PRIMARY` directly and
counts lane switches, and fails as above without it.

Still true at `0b1f1fb7ff`; the subtest also expects `MAV_RESULT_FAILED`
now. A further lane switch count after the RTL, tried in the 2026-09-29
round, was dropped before the push: the disarmed force changes the lane
without printing "EKF3 lane switch", so it could not detect anything.
The output above was taken at `48e5f44df7` and stands as taken.

**Armed without `EK3_OPTIONS` bit 1 the selection is inert.** `_primary_core`
reaches `primary` by exactly two routes: the `ManualLaneSwitch` branch
(`:967-973`), which runs whatever the arm state, and the disarmed force (`:1028`,
gated on `!armed` and `core[user_primary].healthy()`). So the feature works on
the ground either way and in flight only with bit 1 - which is the case an RC
switch exists for. It now warns rather than reporting success, and the
`EK3_PRIMARY` description says so.

Superseded 2026-09-29: warning was not enough. The warned request still
wrote `EK3_PRIMARY`, which the disarmed force then applied at landing, so
the lane moved after the operator was told it would not. It is refused
at `0b1f1fb7ff`; see section 5.

The motivating flight is unaffected: **SFD-O4 log14 flew `EK3_OPTIONS` = 62**,
which carries bit 1, with `EK3_IMU_MASK` 3, `EK3_PRIMARY` 0 and
`EK3_SRC_OPTIONS` 8. Checked rather than assumed, because the commit message's
causal story depends on it.

**Lua no longer moves the lane.** `ahrs:set_posvelyaw_source_set()` is used by the
shipped `ahrs-source-extnav-optflow.lua` applet and three examples to switch sets
*automatically on sensor health*. Under `SRC_PER_CORE` that would have become
automatic lane switching, handing position and yaw discontinuities to the
position controller, from a script that only asked for sources. The intent is now
a defaulted parameter taken from the caller, so RC and MAVLink select a lane and
Lua and Replay do not.

Replay taking the default is deliberate and costs nothing measurable: the DAL
event records the set, not the caller, so it cannot distinguish them, and
`frontend->primary` has no effect on filter maths - its only consumers are
`XKF4.PI` and the primary-only logging gates. Passing `true` there would instead
break `check_replay.py` on any pre-change log from a bit-3 vehicle, which
compares base core *N* to replay core *N*+100 and would raise `KeyError` on a
core the base never logged. The faithful alternative, new `AP_DAL::Event` values
that record the intent, is noted for a maintainer rather than taken here.

### 5. Refusing what cannot be done (2026-09-29, tier 2, SITL A/B)

Taken at `0b1f1fb7ff`, after an AP-Review round and a Claude plus Codex
review of the pushed `de049bb620`.

AP-Review ISSUEs, fixed in `2f71133d96`:

- Armed without `EK3_OPTIONS` bit 1 the request warned and still wrote
  `EK3_PRIMARY`; the disarmed force (`!armed` and `healthy()`) then moved
  the lane at landing. Now refused.
- `_primary_core.set()` changed a parameter without telling the GCS, so a
  stale parameter table could put it back. Now `set_and_notify()`.

Review BUG, fixed in `242c23708d`, `c90f039466`, `3254490529`: every
caller reported success after a refusal. `NavEKF3::setPosVelYawSourceSet`
and `AP_AHRS::set_posvelyaw_source_set` return bool (the AHRS one false
also in a build without EKF3), the RC switch prints "Using EKF Source Set
N" only on success, and `MAV_CMD_SET_EKF_SOURCE_SET` answers
`MAV_RESULT_FAILED`.

How the refusal works at `0b1f1fb7ff`, from the source
(`AP_NavEKF3.cpp:1150-1181`): the checks run only with `select_lane` and
`SRC_PER_CORE`, and only when the lane asked for is not already primary
(`source_set_idx != primary`), so a repeated request is not refused and
one for a different lane still warns every time. `core == nullptr` is
refused as "has no lane". Both refusals return before the DAL
`setSourceSet` event and before `sources.setPosVelYawSourceSet()`, so a
refused request changes neither the sources nor the log. The `EK3_PRIMARY`
description now says the selection is refused, and the parameter left
unchanged, in both cases.

`EK3_SourceSetSelectsLane` gained three checks: a `PARAM_VALUE` for
`EK3_PRIMARY` arrives after a selection (checked before
`assert_parameter_value`, whose own request would answer it), the no-lane
request expects `MAV_RESULT_FAILED`, and an armed request with
`EK3_OPTIONS` 0 expects `MAV_RESULT_FAILED` and leaves `EK3_PRIMARY` 0.

| code under test | result |
|---|---|
| `set()` instead of `set_and_notify()` | fails, "EK3_PRIMARY changed without telling the GCS" |
| without the armed refusal | fails, "want=0 got=1" |
| without MAVLink `FAILED` | fails, "Expected MAV_RESULT_FAILED got MAV_RESULT_ACCEPTED" |
| `0b1f1fb7ff` | passes |

`EKF3SRCPerCore`, `ScriptingAHRSSource` and `MAV_CMD_SET_EKF_SOURCE_SET`
also pass at `0b1f1fb7ff`. Every commit builds on its own.

Rejected: a `healthy()` gate on the selected lane. AP-Review itself
measured `healthy()` true for a lane that has just stopped aiding, so the
gate would not stop the case it is meant for, and it would refuse the
bit-1 selection whose description promises no health checks. See "No
health gate" below.

Documented, not fixed:

- Replay recovers the selected lane from the `EK3_PRIMARY` PARM record
  that `set_and_notify()` logs, and only builds with a GCS write that
  record. Derived from the source, not measured.
- The RC switch path has no automated test; the MAVLink path carries the
  coverage.

Owed: Replay against SFD-O4 log11 and log14 has not been re-run for the
refusal change. log14 flew with bit 1 set, so its selection should not be
refused, but that is a claim about `0b1f1fb7ff` until replayed.

PR description rewritten 2026-09-29.

## Known and deliberately not fixed here

Name these in the PR description. A reviewer who finds them first will assume
they were missed.

**Automatic lane switching changes the source set, unguarded and on by default.**
This is the same conflation the PR fixes, running the other way. Under
`SRC_PER_CORE` each core fuses the set with its own index, so whenever the
error-score selector at `AP_NavEKF3.cpp:978` moves `primary` it also changes
which sources are steering the vehicle - with no operator involvement and no
statustext saying the sources changed. `EK3_SRC_OPTIONS` bit 3 and `EK3_OPTIONS`
bit 1 are independent, so this is the default configuration for a bit-3 vehicle.
Fixing it means deciding whether a health-driven lane change may silently
re-source the vehicle, which is a larger question than this PR.

**No health gate on the selected lane.** `switchLane()` checks only
`new_lane_index >= num_cores`, so an RC switch or a MAVLink command can make an
unaligned or diverged lane primary in flight. Left alone on purpose:
`EK3_OPTIONS` bit 1's own description already promises "no health checks will be
performed on the selected lane", and silently refusing the request would
recreate the reported-success-with-no-effect bug this change exists to remove.
The disarmed route (`:1028`) does check `healthy()`, so a disarmed selection to
an unhealthy lane is a silent no-op - pre-existing, and not made worse here.

Raised again in the 2026-09-29 review and rejected again, now with a
number: AP-Review measured `healthy()` true for a lane that had just
stopped aiding, so the gate does not catch the lane it is meant to. The
refusals added at `0b1f1fb7ff` are for requests that cannot take effect
at all, and are reported as failures, which is a different thing from
refusing one that can.

**`get_posvelyaw_source_set()` still reports a set that describes no core.**
`NavEKF3::get_active_source_set()` returns `sources.active_source_set`, which
under `SRC_PER_CORE` is not what any core is running. The shipped `ahrs-source`
applets do a set-then-read-back against it. Same defect class, untouched.

**Throw mode's source switch moves no lane under `SRC_PER_CORE`** (found
2026-10-03, tier 3: inspection at SmallFastDrone-4.7.2-beta `9238f92e42`, not
flown or tested). `THROW_SRC_INI` on entry and `THROW_SRC_SET` on completion
or abort call `ahrs.set_posvelyaw_source_set()` with the default
`select_lane=false` (`ArduCopter/mode_throw.cpp:79`, `:106`, `:951`). On a
bit-3 vehicle that prints "Throw: EKF Source Set N" and changes no core: the
log11 lie this PR removes for RC and MAVLink, left in place for throw.
`ThrowDropSourceSwitch` and `ThrowAbortRestoresSourceSet` pass because they do
not set `EK3_SRC_OPTIONS` bit 3. The throw side is #32475's; see
`../32475/README.md`. Whether throw should move lanes in flight at all is the
same armed-lane-switch question as `EK3_OPTIONS` bit 1, so it is recorded
here rather than fixed.

## The objection this PR has to meet

Source sets and cores are orthogonal concepts and should stay that way; the EKF3
playbook says so in as many words. This change ties them together.

The answer is that `SRC_PER_CORE` is the one configuration where the code has
already made them identical - core *i* is permanently set *i*+1 - so a request
naming a set has no other meaning available to it.

The alternative, **measured and rejected**: leave the behaviour alone and
document that the switch does nothing under this option. That keeps the concepts
clean and keeps a control that silently lies, which is what cost log11's sortie.

## Still owed

- ~~`EK3_PRIMARY`'s `@Description`~~ - done at `869228bb9c`, corrected at
  `b3141460e1` to say that the parameter selects the lane while armed **only**
  under `EK3_OPTIONS` bit 1. `param_parse.py` renders the new text; its one error
  is a pre-existing duplicate in an unrelated Lua driver.
- **Squash to four commits and reword `d7d232da5a`.** Its body still says
  "the documented preference without it" and calls lane 0 "the safe direction",
  both corrected above, and reads `XKFS.SS` as the tell when under `SRC_PER_CORE`
  that field is just the core index. Needs a grant covering history rewriting.
  Done before the PR was opened: `de049bb620` carried six commits, and the
  behaviour commit's message (now `f082bc5ef1`) no longer says either.
- Replay of log11 and log14 at `0b1f1fb7ff`, for the refusal change
  (section 5).
- Build across vehicles. AP_NavEKF3 is shared with Plane, Rover, Sub and Heli;
  only Copter has been built.

## Tests

`EK3_SourceSetSelectsLane` (`c718acdedb`) flies the `EK3_PerCoreLogging`
configuration - GPS on core 0, VICON on core 1, `ManualLaneSwitch` set - and
asserts the lane follows the set both ways and that a set with no core warns
rather than reporting success. Extended at `0b1f1fb7ff`; see section 5.

**It fails without the change**, on the first wait, never seeing a lane switch.
Verified by removing the hunk, rebuilding and re-running.

Nine source-set tests pass with it: the new one plus `EK3_PerCoreLogging`,
`EKF3SRCPerCore`, `EKFSource`, `EKFSourceSetFailsafe`,
`MAV_CMD_SET_EKF_SOURCE_SET`, `EK3_NoGPSLeakWhenNotSource`,
`ThrowDropSourceSwitch`, `ThrowAbortRestoresSourceSet`.

## Consequences for a `SRC_PER_CORE` vehicle, for the PR description

Derived from the source, not measured, except where a log is named:

- A core can only fall back to flow if **its own** set names flow for velocity:
  `readyToUseOptFlow()` tests `useVelXYSource(OPTFLOW, core_index)`. With SRC1
  GPS-only and SRC2 flow-only, no lane can make the AID_ABSOLUTE to AID_RELATIVE
  transition on GPS loss - core 0 goes AID_NONE instead. Reaching that transition
  needs one set holding `POSXY=GPS` **and** `VELXY=OPTFLOW`.
- Combined with `ManualLaneSwitch` there is no automatic escape either, so
  denying GPS with the `GPS_DISABLE` RC option leaves such a vehicle
  dead-reckoning on lane 0 rather than moving to a healthy flow lane.
- RC aux function 103 (`EKF_LANE_SWITCH`) is a no-op under `ManualLaneSwitch`:
  `checkLaneSwitch()` returns immediately.

## File map

| Path | What |
|---|---|
| `plots/srcset_lane_before_after.png` | log11 (before) against log14 (after) |
| `plots/make_plots.py` | regenerates it |

No `data/`: both inputs are real flights and this repo is public. The logs are
named above and resolved by `find_log.py`.

## Reproduce

```sh
export AP_LOG_ROOTS=<wherever SFD-O4 lives>
cd plots && ./make_plots.py
```

For the test:

```sh
./waf configure --board sitl && ./waf copter
Tools/autotest/autotest.py test.Copter.EK3_SourceSetSelectsLane
```

## Redesign for tridge and peterbarker (2026-10-03; pushed as `44fe0dba8b`)

tridge (CHANGES_REQUESTED 2026-09-30): why is Lua different from RC; make
it all EKF internal. peterbarker: set the lane in the loop. User chose the
redesign. Local branch `fix/34456` on PR head `a04fb2dbbd`, six new commits
plus fixups:

- `setPosVelYawSourceSet` latches `sourceSetLane` under bit 3;
  `UpdateFilter()` uses it as `user_primary` while bit 3 stays set.
  EK3_PRIMARY is never written. `select_lane` removed from AP_AHRS and EKF3;
  RC_Channel returns false on refusal (bot point 2).
- A selection before the cores exist is kept (bot point 1); if no core runs
  it, "has no lane" is sent once the cores run and the latch dropped.
- Refusals kept at the call: no lane, and armed without bit 1.
- Consequence: the extnav-optflow Lua applet now switches lanes under bit 3.
  Its binding returns void, so it cannot see a refusal.
- Test reworked: lane via statustext counts and XKF4.PI/MSG from the log;
  Lua leg; DO_AUX_FUNCTION FAILED; boot at set 2 -> lane 1; boot at set 3 on
  two cores -> warning, lane 0. Passes; PR head fails (EK3_PRIMARY written);
  intermediate local build fails the set-3 boot leg; a no-latch build fails.
- Replay of a SITL LOG_REPLAY flight: replayed cores follow the same lane
  sequence (PI 0,1,0,1,0). check_replay FAILS identically with the PR-head
  Replay (pre-existing: a set selected ~1 s after boot is lost because the
  replayed cores initialise later). log11/log14 not on the local log roots;
  the server share is not mounted here, so the flight-log replay is still
  owed.
- Codex: two findings (latch survives clearing bit 3; boot set with no lane
  silently ignored), both fixed; final pass clean.

Pushed 2026-10-03: a04fb2dbbd -> c7d1d732fe (fast-forward, 6 new commits, each built on its own).
Reply posted 2026-10-03: https://github.com/ArduPilot/ardupilot/pull/34456#issuecomment-5973749744

## 2026-10-30: flown selections on the beta

SFD-O4 on `52b1d36f` (`EK3_SRC_OPTIONS 8`, `EK3_OPTIONS 94`, bit 1 set).
log61 (3408138/639): set 2 disarmed at 136.7 s, "EKF3 lane switch 1" 6 ms
later; set 1 armed in ACRO at 268.5 s, lane 0 in 6 ms. log63 (3408138/643):
set 2 armed in LOITER at 235.3 s, lane 1. log64 (3408138/645): set 2 at
5.6 s and set 1 at 54.4 s, both disarmed. Every selection reached its lane.
The log14 Replay owed above is still owed.

## 2026-10-30: description, the retry question, a late REV3 in Replay

AP-Review at `62e7e604d0` (rebase plus the `ff1223799d` AP_DAL_Standalone
stub): nothing blocking. Two should-fix items, both non-code, and one minor.
No commits this round; the head stays `62e7e604d0`.

**Description.** The Testing and Description sections still described the
`0b1f1fb7ff` design (`EK3_PRIMARY` written with `set_and_notify()`, Lua
excluded, the lane reaching Replay through the PARM record). Redrafted to
the code as it is: the latched lane in `UpdateFilter()`, one setter for
every caller, the boot selection and its REV3 retry, the Lua binding's
return value. The log14 plot is kept, captioned as an earlier revision; the
"after" evidence is now the 2026-10-04/05 flights from the thread. Not
posted.

**peterbarker's retry question** (`AP_NavEKF3.cpp:940`, 2026-10-14,
unanswered). The bot's answer, persistent state, is true but not what makes
this event different: `resetHeightDatum` lost is persistent too. What is
different is that every other EKF3 event acts only on running cores
(`if (core)`, or a loop over `num_cores`, which is 0 before
`InitialiseFilter()`), so one made before the cores exist does nothing in
the flight either. A source set selection is stored in AP_NavEKF_Source
(and under bit 3 latched as the lane) and applied when the cores start,
and the RC switch's first read at boot typically precedes both the cores
and DAL logging (log: 4.4 s against 5.06 s). `set_terrain_hgt_stable()`,
the one other state-setting event, is resent by Copter every loop. Reply
drafted, not posted.

**Late REV3 in Replay (minor).** The bot's source ordering is right: a
retried REV3 replays through the same setter, so Replay applies the armed
gate with its own armed state. But the suggested fix, skipping the gate in
Replay, does not close it, and the route the bot named fails earlier.

Measured with a throwaway SITL test (not committed): two cores, bit 3,
SRC2 a copy of SRC1, `EK3_OPTIONS` 0, `LOG_REPLAY` 1, `LOG_DISARMED` 0.
Set 2 selected disarmed ("EKF3 primary changed:1"), armed 10.9 s on the
ground, disarmed, 20 s of persistence logged.

- The REV3 lands at byte 1603, before the first RFRN and 53 kB ahead of
  the `EK3_SRC_OPTIONS` PARM record (byte 54514). Replay applies PARMs as it
  meets them, so it takes the selection with bit 3 still clear and never
  latches the lane. The armed gate never runs; Replay's cores do not exist
  yet.
- Flight `XKF4.PI` 1 for 10.9 s armed and 14.9 s disarmed. Head Replay
  (`e6a810ee`): PI 0 for all of it. Replay with the gate skipped under
  `APM_BUILD_TYPE(APM_BUILD_Replay)` (`1dbbe3b1`): identical, PI 0
  throughout.
- With `--parm EK3_SRC_OPTIONS=8`, both Replays latch the lane and go to
  PI 1 50 ms after disarm, but fly the whole armed 10.9 s on lane 0: armed
  without bit 1 nothing moves the lane until disarm, in Replay as in the
  flight, and the flight's lane at log start is not in the log.

So the only route on which the gate itself bites is a logger refusing the
REV3 from a disarmed selection until after arming, with logging running.
In SITL a refused replay block while logging disarmed panics
(`AP_Logger.cpp:802`); on hardware it means dropped DAL blocks, which
Replay cannot reproduce anyway. Left as it is; recorded as a known
limitation in the description draft.

Side observation, not acted on: `WriteReplayBlock()` returns false if any
backend refuses, and the MAVLink backend refuses everything until a client
streams (`WritesOK()`). With `LOG_BACKEND_TYPE` including MAVLink and no
client, `log_event3()` never returns true, so the retry writes a REV3 to
the file log every `UpdateFilter()` for the rest of the flight. Every other
DAL message is already force-rewritten each frame in that configuration
(`_end = 1`), and SITL panics on it, so it is the existing degenerate case,
not a new one.

Tests at `62e7e604d0` (copter `96fc6eb3`): `EK3_SourceSetSelectsLane`,
`EKF3SRCPerCore`, `ScriptingAHRSSource`, `MAV_CMD_SET_EKF_SOURCE_SET` all
pass. CI's replay job builds (`--debug --disable-scripting` replay, then
`--no-gcs` `tool/AP_DAL_Standalone`).

No code change this round, so nothing was pushed; the description and the
reply to peterbarker are drafts held for Andy to read before posting.

## 2026-10-31: description and replies posted

Description replaced with the 10-30 draft (the selected set picks the lane; EK3_PRIMARY never written). The original body is kept in that session's scratchpad only; the PR history shows it.
Reply posted: https://github.com/ArduPilot/ardupilot/pull/34456#issuecomment-6548810405 (peterbarker: why the source set event gets a retry).

## 2026-11-07: an RTL after a flow-set selection flew to the flow lane's home, SFD-O4 log88 (tier 1, 1b)

The SFD beta (refresh13 topup1, build reporting `ea9c6ab5`) carries this
PR at the head `62e7e604d0`. SFD-O4 log88 (3408138/701): source set 2
selected by switch at 135.7 s in ACRO, "EKF3 lane switch 1" 6 ms later,
and never switched back. The selection did what this PR intends. What
followed is a consequence of it, not a defect in it: an RTL by switch at
298.5 s flew on core 1, a relative-aiding flow lane with no absolute
position, whose position was then 173 m from core 0's (GPS). The vehicle
was 63-67 m from home with home at 101-107 deg; core 1 put home 108-110 m
away at 295-299 deg. RTL flew 290-294 deg at 30 m/s, read itself home at
303 s 163 m from it, and held there until the pilot took over at 308.2 s.

Why core 1 was that far off is #34941's record (2026-11-07): through
sustained ACRO the flow lane spends most of its time past the 45 deg flow
tilt gate on the IMU alone. Replay of log88 reproduces both cores exactly.

Open, for the description at least: with GPS on another lane, selecting
the flow set leaves every mode that flies to home or to a location on a
position with no absolute reference. A flow-only vehicle has no better
one and relies on RTL using it, so a guard (an RTL entry that selects a
lane with an absolute position when one is healthy, or a warning) would
be a vehicle-level decision, not this PR's. `FS_DR_ENABLE` RTL would act
the same way on this lane; core 1 never set the dead-reckoning bit on
logs 87 or 88, so it did not.

## 2026-11-24: rishabsingh3003's review (2026-11-23)

He asks for the PR to refuse a source set selection under `EK3_SRC_OPTIONS`
bit 3 rather than move the lane. With a source set per core the sources are
fixed to the cores, and a lane is picked with `EK3_PRIMARY` (and
`EK3_OPTIONS` bit 1), which MAVLink and Lua can already set. A selection
that moves the lane extends what a source set means and overrides
`EK3_PRIMARY`. Refusing keeps the ACK honest and drops the DAL change,
which he notes may keep old Replay logs working. An RC lane switch, if
wanted, would be its own aux function. tridge's 2026-09-30 change request
is still recorded. No reply; a design decision for Andy. The beta flies the
lane-moving form (the 2026-11-07 section above).

Decided 2026-11-24 (Andy): cut this PR to the bug fix, refusing a source
set selection that changes nothing under `EK3_SRC_OPTIONS` bit 3 rather
than moving the lane, which drops the DAL change; lane selection goes in a
new PR as its own aux function. Not started.

## 2026-11-24 (evening): rewritten as the bug fix, local `fc/34456-refuse4` (`a2c786613f`), not pushed

On master `68b1a73ef2`, from scratch. Eight commits: the source set
library, NavEKF3, AHRS, MAVLink, RC and the Lua binding each pass on
whether a selection was taken (refusing only an index out of range, which
callers already filtered), then `b235976bd6` refuses a selection under
`EK3_SRC_OPTIONS` bit 3, and `a2c786613f` tests it. NavEKF3 logs the
Replay event only for a selection taken; no DAL change. Dropped: the lane
selection (`b6f517a189`), both DAL commits, the named option accessor and
the ahrs-source-extnav-optflow applet change. Under bit 3 the selected
set was never read (`MAX_EKF_CORES` is 3, the number of sets), so old logs
replay as before. Flash +88 bytes on MatekF405 and Pixhawk1-1M.

SITL, tier 2: `EKF3SRCPerCoreSelection` passes 3 of 3 and fails without
the refusal (ACCEPTED at the first command), with a refusal that still
assigns the set (XKFS.SS 1 after the bit is cleared) and with refused
selections logged for Replay (REV3 `[14, 15, 15, 14, 14, 13]` against
`[14, 13]`). `MAV_CMD_SET_EKF_SOURCE_SET`, `EKF3SRCPerCore` and
`ScriptingAHRSSource` pass; Replay and Plane build.

Review: gate clean; Codex cold read of the whole diff and of each test
version, audit of the thread (rishabsingh3003, tridge, peterbarker,
AP-Review) all CLOSED. Taken from the cold reads: REV3 and XKFS checks,
dropped-block check, distinct messages for the aux command and the switch,
`EK3_SRC_OPTIONS` text saying EK3_PRIMARY sets the preferred core, and
the RC message naming `EK3_SRC_OPTIONS` (the audit reads this PARTIAL, as
it does not say "per core"; left, as RC cannot know the reason).

The SFD beta flies the lane-moving form. With this version a source set
switch under bit 3 is refused, so a vehicle that moved lanes that way
needs the new aux function 188 (and `EK3_OPTIONS` bit 1 in flight). The
new PR, on local `fc/ekf-primary-aux6`, sets `EK3_PRIMARY` from a switch;
it gets its own entry once opened. Description and reply drafted, not
posted.

Pushed 2026-11-24 as `a2c786613f` (force, over `62e7e604d0`, kept locally as
`pre-rewrite/34456`). The aux function is open as #35366. The description,
title and reply to rishabsingh3003 (issuecomment-7136266821) posted the
same day; the old description is the one the sections above describe.

## 2026-11-26: merged

Merged to master on 2026-11-26 (14:28Z) as eight commits, `1d6194993f` to
`ee87dc0c30`, patch-identical to the head. #35366's test conflicted with
its test and was rebased onto master on 2026-11-27. SFD refresh5 carries
it in prs.txt's merged list.

## 2026-12-05: the refusal in flight, SFD-O4 log114 (tier 1)

First flight of the merged version, on the SFD beta (`69aede65`), with
`EK3_SRC_OPTIONS` 8 and an RC switch still on `RCx_OPTION` 90. Twice in
acro the pilot moved it to set 2 and back: "EKF Source Set 2 refused:
check EK3_SRC_OPTIONS", then "Source Set 1 refused", and `XKF4.PI` stayed
0 for the whole flight, so the lane did not move. Picking the lane in
flight is #35366's switch, which this flight did not have set up.
