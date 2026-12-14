# PR #34292 - optical flow minimum focus height (FLOW_HGT_MIN)

Analysis archive for [ArduPilot/ardupilot#34292](https://github.com/ArduPilot/ardupilot/pull/34292).

**Read this before changing the code.** Changes that look right from the
source and measured worse are in the "Measured and rejected" tables under
round 3 (2026-09-17) and the round of 2026-09-29 at the end. Read both
before touching the gate.

2026-11-18: PR head `3f8f6f29c1`, two commits on master `321896137f`,
retitled "AP_NavEKF3: hold ground zeros off while the range finder reads
airborne". It replaces the whole branch described below: FLOW_HGT_MIN
went upstream as #35077's FLOW_ALT_MIN and the landed zero as #35105, and
what is left is a range finder check on both ground zeros. See "2026-11-18"
at the end. Everything above that section describes earlier heads.

2026-10-13: PR head `9e086e9d5d`, 20 commits on `1f1251a67e`, pushed
2026-10-13. The fix round for its AP-Review (two test-only fixups) is on
the local branch `fix4/pr-flow-hgt-min`, not pushed; see the last
section. The next paragraph is the header as of 2026-10-12.

2026-10-12: PR head `f9cae55929`, 18 commits on `1f1251a67e`, pushed
2026-10-11. The fix round for its AP-Review is on the local branch
`fix2/pr-flow-hgt-min`, not pushed; see the last section. The next
paragraph is the header as of 2026-10-11.

2026-10-11: PR head `5240bea63a`, 17 commits on `1f1251a67e`, pushed
2026-10-08. The fix round for the AP-Review of that head is on the local
branch `fix/pr-flow-hgt-min`, not pushed; see the last two sections. The
next paragraph is the header as of 2026-09-29.

Current head `2714d632d1` (branch `pr-flow-hgt-min`, andyp1per fork), 20
commits rebased onto master on 2026-09-29; the previous head was
`2f411ad1c4`. See "Round of 2026-09-29" at the end. The rest of this
header is as of 2026-09-10.

Branch `pr-flow-hgt-min` (andyp1per fork), base `master`, head
`a204212074`, pushed 2026-09-10 18:40Z. The three commits that added,
removed and then properly replaced the terrain-estimator flag were folded
into one before pushing, so the PR is 16 commits; verified as an identical
tree by an empty `git diff` and a range-diff. tridge's three threads are
answered in the PR.

**Two sessions worked this branch on 2026-09-10 and each force-pushed over
the other's base.** The tridge round below was built on `946708d630`,
rebuilt after a reword at `87131f91a7`, and rebuilt again onto `5def1557bd`
once the commit fold landed. Every rebuild was verified as an identical tree,
so the measurements keep their values; only the SHAs moved. The local
`pr-flow-hgt-min` is older still and never saw any of it. Check
`git fetch origin pr-flow-hgt-min` before trusting a head named here. The head was
`292ec09fef` when this record was opened; four review rounds have moved it
since, and the sections below say what changed. The tip was `84ec31a99d`
until a rebase renumbered it to `76d3538247`, then a rebase onto current
master renumbered the whole branch again to the `946708d630` series.

Split out of #33484 on 2026-09-04 after rmackay9 reviewed the parameter there
and asked for it to live in the flow library. The mechanism is unchanged from
the version flown on that branch; what moved is where the parameter lives and
how its value reaches the filter.

## Status

Mechanism flight-validated on the 4-inch quad as `EK3_FLOW_MIN_H` (log67, see
#33484's README). Re-implemented as `FLOW_HGT_MIN` in the flow library and
re-verified in SITL; the re-implementation itself has not been flown.

Under review. tridge's automated pass has run five times, most recently
2026-09-10 at `337cf08df6`; tridge himself left four inline comments on
2026-09-09, all answered; and peterbarker requested changes on 2026-09-04, his
six inline comments answered on 2026-09-05 and the review not withdrawn. Every
round is recorded under "Review" below, including the findings that were
rejected.

The 2026-09-10 round's two code findings were both fixed the same evening, at
`c08eaf0e43`, but the round itself has no reply, so the PR still reads as an
open BUG. See "Automated round of 2026-09-10" at the end.

2026-09-29: all open review threads answered at `2714d632d1`, including the
2026-09-23 dev-call action on the AGL KF (measured and rejected) and the
SITL split (now #34533). See "Round of 2026-09-29" at the end.

A question raised on 2026-09-05 about whether the flown 0.1 m value sat under
the EKF's rangefinder clamp was resolved the same day from log67: it did not,
and the flight evidence stands. See "Open question: was the flown value inside
the rangefinder floor?".

## Review 2026-09-10: the floor fuses a zero-velocity measurement, and nothing says so

The reviewer built the branch and ran `test.Copter.OpticalFlowFocusHeight`:
passes, all three subtests, peaks 0.028 / 1.078 / 0.972 m/s, consistent with
the numbers below. Everything this record marks settled was re-verified
against the current tree and holds - see "verified clean" at the end.

**M1. The zeroed sample is fused as a full-confidence "zero ground motion"
measurement.** Zeroing `flowRadXYcomp` does not mark the sample absent - it
makes the observation "the LOS rate is zero", i.e. the vehicle is not moving
over the ground. `R_LOS` is set from `EK3_FLOW_M_NSE` and is **not** inflated
while the floor is active, and the fabricated zero passes through the
ordinary `EK3_FLOW_I_GATE` test. Two consequences that appear in neither the
description, the parameter doc, nor the code comment:

- On a vehicle genuinely translating below the floor, NE velocity is
  actively dragged to zero. `f66adf417c`'s own body concedes this and
  answers it with a 5 m clamp - but 5 m is high enough for a copter in
  flow-only Loiter to be doing several m/s underneath it. The clamp stops a
  typo, not a plausible mis-set.
- Fusion refreshes `prevFlowFuseTime_ms`, which feeds `flowFusionTimeout`,
  `optFlowUsed`, `attAidLossCritical`, `haveRecentFlowVel` and
  `doingFlowNav`. While the floor is active the EKF reports flow aiding
  healthy on data it did not measure, and the 5 s timeout that would drop it
  out of `AID_RELATIVE` cannot fire.

That second point is the design's actual content: not "ignore the flow" but
"substitute a zero-velocity pseudo-measurement and keep the aiding-health
timers alive on it". That may be right for the near-ground case, but it has
to be stated, with the answer to "what if it really is moving". Consider
inflating `R_LOS` while the floor is active so the fabricated zero acts as a
soft prior rather than a measurement.

**M2. The zeroed sample also reaches the terrain estimator - and on Plane
that is its only effect.** The new block runs *before*
`EstimateTerrainOffset(ofDataDelayed)`, which fuses `flowRadXYcomp` into
`terrainState`. Plane defaults `EK3_FLOW_USE=2`, so `fuse_optflow` is false
and `FuseOptFlow` only computes variances - **the terrain estimator is the
only live consumer of `FLOW_HGT_MIN` on Plane.** Failure: Plane with a
downward rangefinder for landing, `EK3_SRC1_POSZ` baro, GPS in use,
`AID_ABSOLUTE`, airspeed >5 m/s so `velHorizSq >= 25`. `cantFuseFlowData` is
then false and the zeroed `flowRadXY` trivially passes the `_maxFlowRate`
term, so on approach below `FLOW_HGT_MIN` the fabricated zero is fused. A
zero LOS rate at non-zero ground speed can only be reconciled by a larger
range, so `terrainState` is driven such that the aircraft appears *higher*
than it is - wrong direction on a landing, and systematic rather than
random. Arguably worse than the garbage it replaces. One-line fix consistent
with the intent: when the floor fires, make the terrain estimator **skip**
the flow (OR a flag into `cantFuseFlowData`), or zero only the copy handed
to `FuseOptFlow`. "Do not fuse" is right for terrain; "assume zero motion"
is only right for the nav path. Derived from source, not measured.

**M3. The parameter doc contradicts the code at the boundary.** The doc says
the value "only has effect above both RNGFNDx_MIN and RNGFNDx_GNDCLR". The
clamp is `rngOnGnd = MAX(ground_clearance_orient(...), 0.05f)`, so the real
condition is `FLOW_HGT_MIN > MAX(RNGFNDx_GNDCLR, 0.05)`. With `GNDCLR = 0`
the doc implies anything above 0 works; it must exceed 0.05. That is exactly
the flown airframe's configuration (`RNGFND1_GNDCLR = 0.0`, per the table
below), so the one case with flight evidence is the case the doc gets wrong.

### Should-fix

- **The protection releases exactly where the flow is worst.**
  `rngValidMeaTime_ms` is stamped only when the backend reports `Good`.
  Below `RNGFNDx_MIN` the backend reports OutOfRangeLow, the timestamp goes
  stale, and the 500 ms freshness term fails. With the shipped default
  `RNGFND1_MIN = 0.20` and `FLOW_HGT_MIN = 0.30`, the floor fires from
  0.30 m to 0.20 m and then releases for the last 20 cm - the part of the
  descent where the sensor is furthest out of focus. The flown airframe had
  `RNGFND1_MIN = 0.01`, so the flight evidence does not exercise this.
  Either latch the zeroing while the last valid range was below the floor
  and the vehicle has not since climbed above it, or say plainly in the doc
  that the feature covers only the band `[RNGFNDx_MIN, FLOW_HGT_MIN]`.
- **Nothing in CI exercises the new replay record with a non-zero value.**
  `Copter.Replay`'s OpticalFlow bit runs `OpticalFlowLimits()`, which never
  sets `FLOW_HGT_MIN`, so `_ROFM.minHeight` stays 0 and `check_replay`
  compares the *disabled* behaviour. Both real bugs this branch hit - the
  ROFH growth misparse and the ROFM dropped in a second log of one power
  cycle - lived in exactly this path and were invisible to the committed
  test. Setting `FLOW_HGT_MIN` in `test_replay_optical_flow_bit` is one line.
- **Fold the fixups: three commits ship known-broken code and three
  messages are stale at HEAD.** `e2253aa930` fails parameter-metadata CI
  until `d4d6cd08dd`; `a3853219dc` grows `log_ROFH` and misparses every
  older replay log until `b470551fbc`, ten commits later; `5d645e53e0`
  reads uninitialised stack and SIGFPEs under SITL until `e7195ee2fd`,
  eight later. A bisect landing in that range crashes. Stale at HEAD:
  `a3853219dc`'s "sits in the replay record beside the sensor position"
  (no longer true after `b470551fbc`) and `e2253aa930`/`5d645e53e0`'s "only
  has effect above RNGFNDx_MIN" (corrected by `f66adf417c` to include
  GNDCLR). Squashing gets this to ~6 commits and removes all three.
- **No diagnostic for whether the floor fired.** `XKF5` carries `FIX/FIY`
  (the terrain estimator's aux innovations) and `normInnov`; nothing
  distinguishes "the sensor reported zero" from "the floor replaced the
  sample". The flight analysis here had to infer it from `FIX/FIY`
  magnitudes. A status bit or one XKF5 flag would make the feature
  reviewable from a log, which matters more than usual for a change that
  silently substitutes a measurement.
- Autotest subtest 1's `wait_groundspeed(0, 0.5, minimum_duration=15,
  timeout=25)` leaves 10 s of slack. It settled immediately in the run
  above (first sample 0.06 m/s), but 40 s costs nothing on a loaded CI box.

### Notes

- The `#endif` on the new block has no trailing `// AP_RANGEFINDER_ENABLED`
  where the same guard elsewhere in the library does.
  Done 2026-09-29 at `2714d632d1`, as
  `#endif  // EK3_FEATURE_RANGEFINDER_MEASUREMENTS` (the guard was changed on
  2026-09-18), on peterbarker's suggestion.
- The bare `500` literal matches an identical bare literal in
  `AP_NavEKF3_PosVelFusion.cpp` - consistent, but this is now the second
  copy and a shared named constant would be better.
- The gate compares vertical height (`rng * prevTnb.c.z`) where a focus
  limit is physically a slant distance. `tiltOK` bounds `c.z > 0.71`, so the
  vertical form fires up to ~40% early - the conservative direction, and it
  matches the parameter's wording. Worth one line in the doc.
- The new comment is six lines over a seven-line block, denser than the
  three-line comment immediately above it. Two of those lines were asked for
  in review; keep the `terrainState` rationale and cut the rest.
- `FLOW_HGT_MIN` reads as a limit on the vehicle rather than the sensor's
  focus limit; `FLOW_FOCUS_MIN` would say what it is. Low confidence - it
  does pair with `FLOW_HGT_OVR`.
- `get_height_min()` silently clamps to 0..5. A GCS will accept 50 and the
  vehicle will quietly use 5. Say so in the doc, or pre-arm on it.
- After an in-flight `InitialiseVariables()` the freshness check can read
  fresh on a stale range (`rngValidMeaTime_ms = imuSampleTime_ms` while
  `storedRange.reset()` empties the buffer, and `takeOffDetected` is not
  reset there). `rangeDataDelayed` keeps its last real value, so the
  practical effect is at most 500 ms of gating on a slightly stale range.
  UNCONFIRMED - which in-flight paths call `InitialiseVariables()` was not
  traced.
- `25c7364cb5` / `d70cb7a058` are the same patches as on #33484 under
  different SHAs; whichever lands second drops them.
  2026-09-29: split out as #34533; see "Relationship to #33484".

### Verified clean on the current tree - do not re-raise

- The ROFH growth bug is genuinely reverted, not moved: `struct log_ROFH`
  and its `"ffffIffffB"` format string are byte-identical to the base, so
  old logs replay exactly as before.
- ROFM is correctly sized and formatted (`RLOG_SIZE` 7, one field, one-char
  units and mult strings), and old logs without it replay with the feature
  disabled because `_ROFM` lives in the zero-initialised DAL singleton.
- Ordering is right: ROFM is written before the ROFH it applies to, so
  `handle_message(log_ROFM)` lands first.
- No double-logging on replay: both estimators get the same
  `_ROFM.minHeight`, both DAL writes match, `IFCHANGED` suppresses the
  second, and `AP_AHRS::writeOptFlowMeas` has exactly one caller.
- The `_end = 1` fix is correct and correctly general - `_end` sits outside
  the compared prefix and is cleared on a successful write; it fixes
  RISJ/REPH/REVH/RWOH/RBOH/RSLL/RTER too. `force_write` genuinely cannot
  cover this: it is set and cleared inside one `start_frame()` and
  push-based writers call `end_frame()` first.
- The SIGFPE is fixed: `flowDataToFuse` is the first term, so short-circuit
  prevents any read of the untouched stack local. No new division is
  introduced - the comparison is a multiply, and `prevTnb.c.z >
  DCM33FlowMin` is enforced by `tiltOK` in the same condition, so the three
  sibling divisions keep their existing guard. The `{}` fix would have been
  wrong.
- The #34305 sibling is not made worse: this PR only ever *writes*
  `ofDataDelayed` under `flowDataToFuse`, so merging it alone does not close
  that exposure either.
- The `#if AP_RANGEFINDER_ENABLED` guard is in scope and load-bearing -
  without it, `rngValidMeaTime_ms` stamped at init plus `rangeDataDelayed.rng
  == 0` would fire the gate for the first 500 ms on a rangefinder-less build.
- `takeOffDetected` is the right flag here despite the playbook's warning
  that it is flow state rather than flight state: this code only runs when a
  flow sensor is feeding samples, which is the only condition under which
  the flag is written at all, and it makes the new block mutually exclusive
  with the pre-takeoff block above it.
- No index collisions: `FLOW` group index 8 is free with no legacy
  conversion, `SIM` 37/38 are free. `param_parse.py --vehicle ArduCopter`
  runs clean and emits the block correctly.
- `flowCalSample` contamination is benign - the calibrator requires
  `|flow_rate.x| >= AP_OPTICALFLOW_CAL_ROLLPITCH_MIN_RADS`, so zeroed
  samples are dropped rather than skewing a scale factor.
- Default 0 is right and does not contradict the flown 0.1; flake8, `diff
  --check`, attribution, prefixes and body wrapping are all clean.

### What the tests actually catch

Subtest 1 (`FLOW_HGT_MIN=3.0`, floor above the vehicle) is the **only** one
that fails on a revert of the EKF3 gate: 0.028 m/s against a 0.5 bound,
where the other two arms show the phantom crossing 0.8 within seconds.
Subtests 2 and 3 pass unchanged on master - 2 is the disabled control, 3
catches a floor that fires at every height. Both are correct to keep, but
neither is a revert detector, so this is one revert detector and two
controls, not three tests. Uncovered: the entire DAL/Replay path with a
non-zero value, the second-log-in-one-power-cycle case, and the Plane
`EK3_FLOW_USE=2` terrain path of M2.

## SITL A/B 2026-09-10: M1 confirmed - the floor costs 5x on a translating vehicle

Run on the PR's own tree (head 76d3538247), Copter SITL, flow-only nav with
an analog rangefinder, hover ~3 m AGL. ALT_HOLD with a pitch stick input, so
the stick and not the estimator decides the real motion; truth is `SIM2`,
estimate is `XKF1`, averaged over samples where truth exceeds 1 m/s.

| arm | FLOW_HGT_MIN | mean truth speed | mean EKF speed | est/truth |
|---|---|---|---|---|
| floor off | 0.0 | 4.32 m/s | 4.32 m/s | **1.00** |
| floor on | 5.0 | 5.19 m/s | 1.07 m/s | **0.21** |

With the floor inactive the EKF tracks ground speed exactly. With the floor
active while the vehicle is genuinely translating underneath it, the
velocity estimate collapses to about a fifth of truth. That is the
fabricated zero being fused as a full-confidence measurement, not the sample
being discarded - discarding it would leave the estimate dead-reckoning near
the last good value, not pulled toward zero.

Caveats worth keeping with the number: this is a deliberately mis-set floor
(5 m, the PR's clamp ceiling) and the flown value is 0.1 m, where the
exposure is far smaller. The point is that the 5 m clamp bounds a typo, not
a plausible mis-set, and that the failure mode is a vehicle which believes
it is nearly stationary while doing 5 m/s. It also confirms the mechanism
behind M2: the same fabricated zero reaches `EstimateTerrainOffset` before
`FuseOptFlow`, and on Plane the terrain estimator is its only consumer.

Not tested here: the Plane `EK3_FLOW_USE=2` terrain path of M2, and whether
`R_LOS` inflation while the floor is active would be enough to make the zero
behave as a soft prior instead.

## Fixes 2026-09-10 (head 337cf08df6): the terrain path and the parameter doc

**M2 fixed.** A sample zeroed by the focus-height check is now withheld from
`EstimateTerrainOffset`. The navigation states can use "no motion over the
ground" as a prior; the terrain estimator cannot, because the only way it can
reconcile a zero LOS rate at a non-zero ground speed is by growing the range,
which puts the vehicle higher than it is on an approach. Range data still
updates terrain as before. **Not measured**: this is the only path the check
reaches on Plane (`EK3_FLOW_USE` defaults to 2 there), and Copter defaults to
1, so no Copter test exercises it - reasoned from the fusion equations.
`OpticalFlowFocusHeight` is unchanged by it, which is the available
regression check.

**M3 fixed.** The description said "above both RNGFNDx_MIN and
RNGFNDx_GNDCLR"; the real bound is `MAX(RNGFNDx_GNDCLR, 0.05)`, so with
GNDCLR at 0 - the flown configuration - the documented "anything above 0" was
wrong by 5 cm.

**M1 documented, not changed.** The parameter description now says the
substitution asserts zero motion rather than discarding the sample, cites the
measured 1.07 m/s against 5.19 m/s of truth, and says to set the value no
higher than a real focus limit. Changing the nav-path fusion - inflating
`R_LOS` so the zero acts as a soft prior - would weaken the phantom
suppression the PR exists for, and there is no measurement here to price that
trade. Left as a design call.

## Review 2026-09-09: tridge on the DAL message ID and the fabricated zero

Four inline comments, all on head `76d3538247`.

**The new DAL message ID must go at the end of `LOG_IDS_FROM_DAL`.** ROFM had
been inserted after ROFH. Moved to the end after RTER, with
`LOG_STRUCTURE_FROM_DAL` kept in the same order. `test.Copter.Replay` passes.

The renumbering is real and was measured: the two A/B builds below differ only
in these files, and their flight logs give ROFH/ROFM/REPH/RTER as
157/158/159/164 mid-list against 157/164/158/163 at the end, so six DAL
messages move.

**The reason first written here for it was wrong, and is corrected in place.**
The claim was that Replay copies the input `FMT` records into its output while
also emitting its own format table, so a shifted ID leaves two names on one
type byte. Replay does not do that. It dispatches on the four-character name
from the log's own `FMT`; `LogReader::handle_log_format_msg` copies each input
`FMT` verbatim; `Write_Emit_FMT` suppresses any format Replay would add
outside types 220-230 in a Replay build; and Replay's own output messages sit
*before* the DAL block in the enum (`LOG_IDS_FROM_NAVEKF3` at
`AP_Logger/LogStructure.h:1288` against `LOG_IDS_FROM_DAL` at `:1341`, XKF1 is
type 44), so they do not move. Replaying `data`'s flow log through a
mid-list Replay binary and an end-of-list one gave **byte-identical output**,
and every scanned log has exactly one `FMT` per type byte.

So the rule stands as the maintainer's, and because stable on-disk numbering
matters to anything outside this tree that caches ID to name - not because a
failure was demonstrated. Do not quote a mechanism for it that has not been.

**"is zero right? if we're actually moving that seems like a bad idea"**,
followed by "possibly just set flowDataToFuse = false?". This is M1 of the
2026-09-10 review above, raised independently and answered the way that
review declined to: the sample is now discarded rather than zeroed. See the
A/B below for what that is worth, which is less than it sounds.

**"what does flowDataValue do??"**, on the pre-existing `flowDataValid = true`
in the carry-test block. It is freshness only - set from `flowValidMeaTime_ms`
being under 1 s old, which `writeOptFlowMeas` stamps only for samples passing
the quality and rate checks. Its three consumers are all reporting, not
fusion: `doingFlowNav` in `updateFilterStatus`
(`AP_NavEKF3_Control.cpp:771`), `getHeightControlLimit`
(`AP_NavEKF3_Outputs.cpp:94`) and `getTerrainAltVariance` (`:587`). The
pre-takeoff block forces it true because the driver reports quality 0 while
the vehicle sits on the ground, so the status flags would otherwise drop while
someone carries it around testing flow. The focus-height gate deliberately
leaves it alone: samples really are still arriving below the focus height, and
clearing it would take `doingFlowNav` down with it rather than letting the
normal flow fusion timeout declare the loss.

### Corrected 2026-09-22, re-derived at 54cd8177fa

"Its three consumers are all reporting" is wrong about one of them.
`getHeightControlLimit()` (`AP_NavEKF3_Outputs.cpp:94`) reaches
`AC_Avoid::adjust_velocity_z` through `AP_AHRS::get_hgt_ctrl_limit`
(`AC_Avoidance/AC_Avoid.cpp:459`), so it is the altitude limit the vehicle flies
to under flow nav, not a report. Clearing `flowDataValid` while the focus hold
is on would therefore switch that limit off at the moment flow is unusable,
which is the wrong direction. The other two (`doingFlowNav` in
`updateFilterStatus`, the range finder innovation report at `:587`) are
reporting as stated, and the fusion path is unaffected either way: the focus
check clears the local `flowDataToFuse`, and `flowDataValid` has no part in it.

Also worth stating in any reply: while the hold is on, samples keep arriving and
passing `writeOptFlowMeas`'s quality and rate gates, so the freshness flag stays
true on its own. The status only goes false when aiding times out.

## SITL A/B 2026-09-10 (head 126cf753c7): discarding halves the collapse, and does not cure it

Same shape as the A/B above and directly comparable: Copter SITL, flow-only
nav with an analog rangefinder, ALT_HOLD at ~2.7 m with a pitch stick input so
the stick and not the estimator decides the real motion. Truth is `SIM2`,
estimate is `XKF1` core 0. Restricted to samples where truth exceeds 1 m/s and
the rangefinder reads 2-4 m, which excludes the descent - both floor arms fail
their `land_and_disarm`, because a vehicle with no usable flow cannot navigate
home, and a raw "truth > 1 m/s" filter sweeps that in and reads 0.21/0.35.

| arm | code | FLOW_HGT_MIN | truth mean | EKF mean | est/truth | const-pos |
|---|---|---|---|---|---|---|
| zero | `946708d630` | 5.0 | 5.33 m/s | 0.93 m/s | **0.17** | 0% |
| discard | `126cf753c7` | 5.0 | 5.78 m/s | 2.21 m/s | **0.38** | 49% |
| control | `126cf753c7` | 0 | 5.11 m/s | 5.08 m/s | **0.99** | 0% |

The zero arm reproduces the 0.21 recorded on 2026-09-05 at head `76d3538247`
under the wider filter, which is what says the two harnesses measure the same
thing.

Two results, and the second is the one that matters:

- Discarding roughly doubles the tracked fraction, 0.17 to 0.38, and the
  filter now says it has lost aiding for about half the window
  (`XKF4.SS` bit 7, constant position mode) where zeroing never reports it at
  all. That is M1's second bullet closing: fusion of the fabricated zero kept
  `prevFlowFuseTime_ms` alive, so the 5 s timeout could not fire.
- **It does not fix the velocity collapse.** `AID_NONE` fuses its own
  synthetic zero velocity to constrain tilt errors
  (`AP_NavEKF3_Control.cpp:419-421`), so a vehicle held below a mis-set floor
  still believes it is doing 2.2 m/s while doing 5.8. The fabricated zero
  comes back through the no-aiding path. Anyone reading "discarding fixes the
  translating case" from the commit message alone would be wrong.

The plot is worth more than the mean here, because the discard arm is not a
flat under-read but a **5 s sawtooth**: the estimate dead reckons up toward
truth, reaches about 2.7 m/s, and snaps back to zero. The cycle is
`readyToUseOptFlow()` keying on sample *arrival*
(`imuSampleTime_ms - flowMeaTime_ms < 200`, `AP_NavEKF3_Control.cpp:561`)
rather than on anything being fused. Samples keep arriving below the focus
height, so the filter re-enters `AID_RELATIVE` immediately after dropping out
of it, `AP_NavEKF3_Control.cpp:448` resets `prevFlowFuseTime_ms` on that
transition, and `velTimeout` zeroes the velocity. Five seconds later the flow
fusion timeout fires again. The first dwell in `AID_NONE` is longer, about
11 s, because gyro bias variance grows without aiding and `delAngBiasLearned`
goes false until the no-aiding fusion pulls it back.

So "discard" gives a cleanly reported loss of aiding only if the vehicle
leaves the floor. Held under it, the filter oscillates. At a real focus limit
the vehicle passes through in well under 5 s and none of this happens, which
is the argument for the parameter's advice rather than for the mechanism.

Caveat carried from the earlier run: 5 m is the clamp ceiling and a
deliberate mis-set. At a real focus limit the vehicle is near the ground and
slow, and it passes through in well under the 5 s timeout, so neither arm's
number describes the intended configuration.

Data in `data/ab-2026-09-10-discard/`, figure
`plots/flow_hgt_min_discard_2026_09_10.png`, regenerated by
`plots/make_plots_2026_09_10.py`. The harness is a throwaway test method in a
scratch worktree; its failure to land is expected and not a finding.

## Fixes 2026-09-10 round two (head 126cf753c7): tridge's round

**M1 fixed, superseding "M1 documented, not changed" above.** The sample is
discarded (`flowDataToFuse = false`) rather than zeroed, which is what tridge
asked for. The earlier decision to document rather than change it is
superseded by his review, not by new evidence; the measurement above says what
it bought and what it did not.

**The M2 fix from `946708d630` was incomplete, and is now redundant.**
`flowBelowFocusHeight` only suppressed the flow-triggered call to
`EstimateTerrainOffset`. That function is also entered on `rangeDataToFuse`
alone - which is true on the Plane approach M2 describes - and it then fused
the fabricated zero anyway. Discarding the sample removes the zero, and the
flag goes with it; the `flowDataToFuse` flag is now passed into
`EstimateTerrainOffset` so "no usable flow sample" is one of the reasons
`cantFuseFlowData` is true. Derived from the source, not measured: no Copter
test reaches it, since Copter defaults `EK3_FLOW_USE=1`.

That parameter also stops the terrain estimator reading `ofDataDelayed` when
`recall()` failed, which is the #34305 exposure. `inhibitGndState` is
unaffected - the new term can only be true when `rangeDataToFuse` is, and that
already forces the branch the other way.

**The parameter description is rewritten again.** `6585d32dfd` had just
finished documenting the zero-motion substitution and quoting 1.07 against
5.19 m/s; none of that survives the change. It now says the flow is discarded
and that a vehicle held below the floor loses flow aiding, which is the
reason to keep the value at a real focus limit.

**The replay coverage gap from the should-fix list is closed.**
`test_replay_optical_flow_bit` now sets `FLOW_HGT_MIN=0.30`, so the ROFM record
carries a non-zero value through the log and the parse. It does not make the
gate fire - `OpticalFlowLimits` flies well above 0.30 m - so what it covers is
the record surviving the round trip, and a misparse reading large is what
`check_replay` would catch. Both bugs this branch hit lived in that path.

## Restructure 2026-09-10: 17 commits -> 12, head 5def1557bd

The three commits that shipped known-broken code mid-branch are folded into
the commits that introduced the defects, so a bisect no longer lands on any
of them:

| defect | was fixed | now |
|---|---|---|
| parameter metadata CI fails | 2 commits later | folded |
| `log_ROFH` grows, misparsing every older replay log | 8 commits later | folded |
| uninitialised stack read, SIGFPE under SITL | 8 commits later | folded |

Also folded: the FLOW_HGT_MIN bound and rangefinder-floor note into the
commit that adds the parameter, and the GUIDED altitude hold into the test
it fixes. The DAL `_end` retry fix moved ahead of the ROFM write it is a
prerequisite for, and the Replay ROFM handler now sits immediately after the
message it handles. The two stale claims are gone: no commit now says ROFH
carries the height, and the "above RNGFNDx_MIN" wording is right from the
start.

Verified per commit across all twelve, not just at the tip:

- `ROFH` format string byte-identical to master at **every** commit, so no
  point in the history misparses an older log.
- `param_parse.py --vehicle ArduCopter` passes at **every** commit.
- Each commit builds `./waf copter`.
- `git diff` between the old head and the restructured head is **empty**, so
  the fold changed no content.
- `OpticalFlowFocusHeight` passes at the head.

## What it does

An optical flow sensor cannot focus close to the ground and what it returns
there is not motion. Below the sensor's minimum focus height the EKF discards
the sample rather than dead reckoning a phantom velocity from it. The check is
driven by the rangefinder, which keeps reporting where the flow does not.

**Changed 2026-09-10 at `c08eaf0e43`: this was "treats the flow as zero motion"
until tridge asked for a discard instead.** The section below, and the M1
measurement, were written against the zeroing behaviour and are kept as
written; see "Zero became discard" for what moved and what it costs.

## Why the parameter moved

The height is a property of the sensor, not the estimator, and belongs beside
the mounting position and `FLOW_HGT_OVR` where someone configuring a flow
sensor will look.

The *decision* did not move with it, for two reasons found while doing the
work:

- The flow library has no height above ground - no rangefinder dependency and
  nothing beyond rover's static `FLOW_HGT_OVR`. Doing the comparison there
  needs its own rangefinder access and tilt correction, which is a second and
  worse answer to a question the EKF already answers at the fusion time
  horizon.
- Suppressing the sample in the library is not the same behaviour. Quality 0
  makes the filter stop fusing and dead reckon, which is the failure being
  prevented. Zeroing the rate leaves the body rate term in `flowRadXYcomp`
  (`ofDataNew.flowRadXYcomp = flowRadXY + bodyRadXYZ`), so the filter sees
  apparent motion equal to the gyro.

So the sensor states "this sample is untrustworthy" and the estimator decides
"therefore assume zero motion".

**Superseded 2026-09-10 by `c08eaf0e43`.** The estimator now decides "therefore
do not fuse this sample", which narrows the gap this bullet describes: not
fusing has the same aiding consequence as quality 0, because neither updates
`prevFlowFuseTime_ms`. What survives is the `flowRadXYcomp` point and the
placement argument - the decision needs the rangefinder and the tilt check, and
the library has neither. The bullet is left as written because it is the reason
the parameter is in the flow library while the decision is not, and that is
still the design.

## How the value reaches the EKF

As data travelling with the sample it describes, exactly as `FLOW_HGT_OVR`
already does: `AP_OpticalFlow::update()` -> `AP_AHRS::writeOptFlowMeas()` ->
`NavEKF3::writeOptFlowMeas()` -> `of_elements.minHeight`, and into the DAL so
Replay feeds the filter the value the flight used. Reading it out of the flow
library's parameters from EKF code would not replay.

`AP_NavEKF2` gains no behaviour but has to round-trip the field. Both
estimators write back through `AP_DAL::writeOptFlowMeas`; if only EKF3 passed
the value the two writes would differ on every sample and
`WRITE_REPLAY_BLOCK_IFCHANGED` would log two records per sample, which replay
would feed back as two samples.

### Superseded 2026-09-05: it rides in a new ROFM record, not in ROFH

The original implementation added `minHeight` to the existing `log_ROFH` DAL
record. That is wrong and tridge's first automated review caught it:
`AP_LoggerFileReader::update()` sizes its buffer from the format stored in the
log being replayed, while `MSG_CREATE` copies `offsetof(log_X, _end)` bytes
from the compiled struct. Growing the struct makes the copy run past the
record, and every field after the insertion point shifts.

Measured on logm2_log4 (ROFH `len=40`,
`fmt=ffffIffffB`) against a build that had grown `log_ROFH` to 44: flow
quality read a constant 89 where the true per-sample values were 70-102, and
`minHeight` read -1.15e14. It happened to be harmless on that log, because
quality is only tested for `> 0` and a negative height can never trip a
`rng < minHeight` cutoff, so the EKF output was bit-identical. Which way it
falls is up to the stack, not the design.

The review's suggested fix, `log_##sname msg{};`, does not work: the memcpy
overwrites the zeroed bytes. The fix used is a new message, `ROFM`, beside
`ROFH`, following `97b5b0448a` which split `RISJ` out of `RISI` for exactly
this reason. Old logs have no `ROFM` and replay with the height at 0, which
is the disabled behaviour.

The paragraph above is left in place because the "travels with the sample"
argument is still why the value is in the DAL at all, rather than read from a
parameter inside the EKF.

### Superseded 2026-10-11: no misparse at the new base, but ROFM is still needed

The rebase onto `1f1251a67e` brought in `9610cb59b7` ("Replay: cope with
logged messages of a different length"): `copy_message()` now zeroes the
struct and copies only the shorter of the logged and compiled lengths, so a
grown `log_ROFH` would no longer read past the record and a new field would
replay as 0. The logm2_log4 numbers above (quality 89, -1.15e14) were taken
with a Replay older than that commit and keep their values.

ROFM is still the right layout, for another reason. `log_ROFH` ends in
`uint8_t rawFlowQuality` and the DAL structs are not packed, so an appended
float sits at offset 40 behind three bytes of padding the format string
cannot describe. Measured 2026-10-11 (tier 2) on the fix branch tip with
the float appended: SITL boot prints "Calculated message length for (ROFH)
based on format field (ffffIffffBf) does not match structure size (44 !=
47)" and "Config Error: See console: Log structures invalid". Inserted
before `rawFlowQuality` instead, the sizes agree (44 and 44), but an old
log's 37-byte payload puts the quality byte into the float and leaves the
quality 0, which `writeOptFlowMeas()` rejects, so every flow sample of an
old log would be dropped on replay (derived from `copy_message()` and the
struct offsets, not measured). The cb90789621 message now gives this
reason. The section above stays because it is the reasoning ROFM was
chosen on, true for the Replay of its day.

## Default

0, off, in the manner of `VISO_QUAL_MIN`. Sensors do not share a focus height.

The check only has effect above `RNGFNDx_MIN`, because below that the
rangefinder stops returning `Good` samples, `rngValidMeaTime_ms` goes stale
and the 500 ms freshness gate fails. With the `RNGFNDx_MIN` default of 0.20 m
a floor below that can never fire. The airframe this was flown on had a
rangefinder valid to 1 cm, which is why 0.1 m worked there - it is a property
of the rangefinder fitted, not a safe global default.

### Added 2026-09-05: there is a second floor, `RNGFNDx_GNDCLR`

Derived from the source, not measured. `NavEKF3_core::readRangeFinder()`
clamps the range the filter ever sees:
`rangeDataNew.rng = MAX(storedRngMeas[...], rngOnGnd)` with
`rngOnGnd = MAX(_rng->ground_clearance_orient(ROTATION_PITCH_270), 0.05f)`
(`AP_NavEKF3_Measurements.cpp:29` and `:85`).

`RNGFNDx_GNDCLR` defaults to **0.10 m** (`RANGEFINDER_GROUND_CLEARANCE_DEFAULT`
in `AP_RangeFinder.h:39`). So on a default airframe the comparison can never
see a range below 0.10 m, and any `FLOW_HGT_MIN` at or below that is a silent
no-op. The useful setting is above both `RNGFNDx_MIN` and `RNGFNDx_GNDCLR`,
which is now what the parameter description says.

Note the parameter is `RNGFNDx_GNDCLR`, not `RNGFNDx_GNDCLEAR`. It was renamed
and converted from cm to m; the old name reads as absent rather than as an
error, which is the trap the root playbook records under "Dead parameter names
read as absent".

## Open question: was the flown value inside the rangefinder floor?

Unresolved as of 2026-09-05. Not an argument against the mechanism - an
argument about whether log67 measured it.

log67 flew `EK3_FLOW_MIN_H=0.1` and descended through RFND 0.115 -> 0.054 m.
For the gate to have fired at all, that airframe's `RNGFND1_GNDCLR` must have
been below about 0.075. If it sat at the 0.10 m default, `rngOnGnd` clamped
the range to 0.10, `0.10 < 0.1` is false, and the floor never ran - which
would mean the improvement recorded in
the private analysis repo had another
cause.

What is known: the private analysis repo records
`RNGFND1_GNDCLR=0.075`, but on a *forward-declared* sensor
(`RNGFND1_ORIENT=0`) that the EKF never consumes, and another
4-inch quad records no rangefinder at all. Tester B's June 4-inch's setting is not recorded in
`../../analysis`, and log67 is not in either repo.

**To settle it:** read `RNGFND1_GNDCLR` (or `RNGFND1_GNDCLEAR` on that
firmware vintage) from log67's parameter dump. Until then, quote the SITL
evidence rather than the flight evidence for this PR.

### Resolved 2026-09-05: the floor fired. The flight evidence stands.

Read from log67 (see `../REPLAY_LOGS.md` to resolve it):

| parameter | value |
|---|---|
| `RNGFND1_GNDCLR` | **0.0** |
| `RNGFND1_MIN` | 0.01 |
| `RNGFND1_ORIENT` | 25 (down), so the EKF does consume it |
| `RNGFND1_TYPE` | 24 (DroneCAN) |
| `EK3_FLOW_MIN_H` | 0.1 |
| `EK3_FLOW_USE` | 1 |
| active source set | 2 (`Using EKF Source Set 2`), `EK3_SRC2_VELXY=5`, optical flow |

`RNGFND1_GNDCLR = 0` gives `rngOnGnd = MAX(0, 0.05) = 0.05 m`, which is below
the 0.1 m floor, so the clamp never defeated it. 856 of the log's 1168 `RFND`
samples read below 0.10 m and 787 below 0.05 m; even the clamped ones enter
the comparison at 0.05, still under 0.1. The gate fired on every sub-floor
sample. `RNGFND1_MIN = 0.01` confirms the "valid to 1 cm" claim, and
`EK3_SRC2_VELXY = 5` confirms flow was the velocity source at the time.

**The criterion stated above was wrong, and this is the correction.** It is
not "GNDCLR below about 0.075", which was reverse-engineered from the 0.054 m
descent reading. The condition is simply

    FLOW_HGT_MIN > MAX(RNGFNDx_GNDCLR, 0.05)

because the clamp raises a low reading to `rngOnGnd`, not to `GNDCLR` itself.
log67 clears it (0.1 > 0.05).

The caveat in "Added 2026-09-05" is unaffected and still matters for everyone
else: with the `RNGFNDx_GNDCLR` default of 0.10 m, `FLOW_HGT_MIN = 0.1` is a
no-op, and the flown value only worked because that airframe had `GNDCLR`
zeroed.

## Evidence

Flight (as `EK3_FLOW_MIN_H`, 4-inch quad, log67, descent through the floor at
rangefinder 0.115 -> 0.054 m): `FIX/FIY` +/-2000-6700 -> +/-200-500, `NI`
pinned 255 -> 3-40, phantom `VN/VE` +/-0.5 -> +/-0.1 m/s, DesRoll/Pitch
+/-14 -> +/-2 deg. Operator: "althold type behaviour close to the ground but
no sudden lean". The rangefinder-clamp question raised against this on
2026-09-05 was resolved the same day in the section above: the floor fired.

SITL (`Copter.OpticalFlowFocusHeight`, three runs, **branch head 292ec09fef**,
the RC-descent version of the test): hover in an asserted altitude band below
the floor on flow-only nav, inject a one-axis flow rate offset with
`SIM_FLOW_OFS_X`. Peak EKF groundspeed 0.029-0.031 m/s with the floor set
against 0.90-1.22 m/s without it.

### Re-measured 2026-09-05 at head 84ec31a99d

The test was rewritten (guided descent, third subtest) so these are not the
same measurement as the numbers above, which are left alone. The hover is now
held at 2.00-2.01 m rather than in a 1.5-2.5 m band, and there are three arms
rather than two. Peak EKF horizontal speed inside the injection window, across
two runs of the current code:

| `FLOW_HGT_MIN` | meaning | peak XKF1 speed |
|---|---|---|
| 3.0 | above the vehicle, floor fires | 0.261, 0.264 m/s |
| 0 | disabled: master's behaviour | 1.125, 1.489 m/s |
| 1.0 | below the vehicle, must not fire | 1.404, 1.564 m/s |

The floor-active arm runs the full 15.8 s window and stays inside
0.02-0.26 m/s. The other two exit as soon as they cross the test's 0.8 m/s
bound, at about 6 s, so their peaks are where the test stopped looking and not
where the divergence ended.

The third arm is the one worth keeping: a floor that fired at *every* height
rather than below its value would pass both of the original two subtests,
because the second disables the feature outright.

### The hold after landing, flown at FLOW_HGT_MIN 0 (tier 1, SFD-O4 log19, 2026-09-29)

On `5adc2ea0`, which carries the focus-hold guard (`7d65ef05d8`) but not
`8a38042ace`. `FLOW_HGT_MIN` 0, so the floor is `rngOnGnd + 0.05`, the value
the airframe should fly. LAND_COMPLETE at 122.5 s, core 1 stopped aiding at
126.20 s, disarm at 127.70 s, relative aiding restarted at 127.715 s. Nothing
restarted in the 1.5 s between the stop and disarm. On logs 18, 20 and 21,
all 43 in-flight stops (flow held off by the tilt limit, which the guard does
not cover) restarted within 5-7 ms, which is what an unguarded stop does, so
the gap is the guard. It is not the 30 s dwell log12 was short of: 5.2 s armed
after landing covers one stop, not the 5 s repeat, and no height reset fired
in flight.

## Plots

`plots/flow_hgt_min_ab.png` - the original, head 292ec09fef. One binary,
`FLOW_HGT_MIN` 3.0 against 0. The figure plots EKF horizontal speed from
`XKF1` over the whole 30 s window and peaks at 0.04 m/s against 2.50 m/s.
Those autotest numbers (0.029-0.031 against 0.90-1.22) are the same runs
measured differently: `wait_groundspeed` reports the first sample crossing its
bound rather than the peak, so it reads lower on the diverging arm. Neither is
wrong; quote the autotest bounds when talking about the test and the peaks
when reading the plot.

`plots/flow_hgt_min_ab_2026_09_05.png` - head 84ec31a99d, all three arms,
regenerated by `plots/make_plots.py` from `data/ab-2026-09-05/`.

`plots/flow_hgt_min_discard_2026_09_10.png` - zeroing against discarding on a
translating vehicle, regenerated by `plots/make_plots_2026_09_10.py` from
`data/ab-2026-09-10-discard/`. This one does need two builds, since the arms
differ by code and not only by parameter.

The floor is fully behind the parameter, so `FLOW_HGT_MIN=0` is master's
behaviour and no second build is needed for either figure.

## Known limit

Zeroed flow does not pin velocity against a continuous divergence force - a
1.5 m/s^2 accel bias ran to 27 m/s in an early test. That is not the
near-ground failure, which is bad flow on a nearly stationary vehicle, and is
what the lockout recovery in #33484 addresses.

## Review

### tridge automated pass 1, 2026-09-04 (head 292ec09fef)

1. Parameter metadata did not parse - the `_HGT_MIN` doc block sat between
   `_OPTIONS`' block and its own `AP_GROUPINFO`, so `param_parse.py` attached
   it to the wrong parameter and CI failed. Real, and the blocking one. Fixed
   by `d4d6cd08dd`.
2. `log_ROFH` grew a field and `MSG_CREATE` does not zero the struct. Real;
   see "Superseded 2026-09-05" above. The suggested fix was wrong.
3. Duplicate commits with #33484. Still open; see "Relationship to #33484".
4. The rangefinder height is taken at the IMU origin, so a large `FLOW_POS`
   biases the check. Real, documented in the parameter description.
5. "the EKF" where only EKF3 acts on the value. Fixed in the description.

Two claims in that review were wrong and are recorded here so they are not
re-raised: the suggested `log_##sname msg{};` does not fix the misparse
(memcpy overwrites the zeroed bytes), and "the first ROFH field whose garbage
value changes behaviour" is false - `heightOverride` was added identically in
2022 by `b15cb46d25` with the same `> 0` gate.

Superseded 2026-10-11, items 2 and the first wrong claim: both describe the
Replay before `9610cb59b7`, which is in the `1f1251a67e` base. Its
`copy_message()` zeroes the struct and clamps the copy to the logged length,
so the memcpy no longer overwrites the zeroed tail and a grown struct no
longer misparses. See "Superseded 2026-10-11" under "How the value reaches
the EKF" for why ROFM is still kept.

### tridge automated pass 2, 2026-09-05 (head 7d8ec8f344)

Its blocking finding was real, and it is the most valuable thing either review
produced. `AP_DAL::WriteLogMessage` returned early when `logging_started` was
false *without setting the `_end` retry flag*, so a record that is only written
when it changes is dropped and, because the struct has already latched the new
value, the memcmp matches forever and no record is ever written.

The first instance of this (before the first log opens) was fixed by
`7d8ec8f344`. The review found the second: a *later* log in the same power
cycle, because the struct stays latched across `stop_logging()`.

Reproduced, not just argued. Downloading a log between two flights in one
power cycle (`AP_Logger_File::get_log_data` calls `stop_logging()`):

```
log 2:  ROFH=2635  ROFM=1     flight 1, floor recorded
log 3:  ROFH=1302  ROFM=0     flight 2, floor absent
```

After the fix both logs carry `ROFM=1` with value 3.0. Note `LOG_DISARMED=0`
does *not* reproduce it: with `LOG_REPLAY=1` the rotate-on-disarm path in
`AP_Logger_Backend::vehicle_was_disarmed()` is explicitly suppressed, so both
flights land in one file.

Fixed generically, by setting `_end` on the `!logging_started` return, which
also answers peterbarker's `force_write` question below.

### peterbarker, CHANGES_REQUESTED, 2026-09-04 (head 7d8ec8f344)

- **"Isn't `force_write` supposed to take care of this?"** He is right that it
  should. It does not, because `force_write` is set and cleared inside a single
  `start_frame()` (`AP_DAL.cpp:46` and `:119`), so it only reaches records
  written from there. That is why `RISJ` escapes and a record written from a
  sensor callback does not.
- **NaN rather than 0 as the unused sentinel**, twice. Not taken: the
  `heightOverride` argument on the same call already means 0-is-unused, and
  the user-facing parameter documents "0 disables it". NaN would make the two
  arguments disagree.
- **"Why the rangefinder and not `terrainState`, like the block above?"** The
  choice is deliberate and the reasoning is now a comment in the code:
  `terrainState` is itself fused from optical flow, so gating flow on it is
  circular, and it is not updated at all when the rangefinder is the height
  source, which is a common flow-nav configuration. The block above gets away
  with it because it runs pre-takeoff.
- **"You check staleness where the above does not."** Necessary here:
  `rangeDataDelayed` holds its last value when the rangefinder stops
  reporting, which is exactly what happens below `RNGFNDx_MIN`.
- **"Tie into `gndOffsetValid`."** Not taken: 5 s staleness is far too loose
  for a sub-metre decision on a descending vehicle, and its
  `activeHgtSource == RANGEFINDER` disjunct is unconditionally true in the
  target configuration.
- **`DCM33FlowMin` ignored.** `tiltOK` added to the condition. It changes
  nothing today, since both consumers of the zeroed rates are already
  tilt-gated, but it makes the tilt projection in the comparison safe to read.
- **Autotest line splitting, and guided rather than RC.** Both taken; see the
  test note below.

## The SIGFPE this PR introduced, and the fix that was wrong

Found on 2026-09-05 after the second review round, from a report of four
crashed tests. Worth recording in full because the obvious fix is the wrong
one.

`ekf_ring_buffer::recall()` (`AP_NavEKF/EKF_Buffer.cpp:53`) only memcpys into
the caller's element `if (ret)`. On failure the local is left untouched, so
`of_elements ofDataDelayed;` in `SelectFlowFusion` is uninitialised stack
whenever `flowDataToFuse` is false - which is most IMU steps, since flow
arrives at about 10 Hz against a 400 Hz filter.

This PR's focus-height check read `ofDataDelayed.minHeight` *without* gating on
`flowDataToFuse`. SITL enables `FE_INVALID | FE_OVERFLOW | FE_DIVBYZERO`
(`AP_HAL_SITL/Scheduler.cpp:199-206`), and `>` and `<` are signalling
comparisons, so a NaN bit pattern in that slot is an immediate SIGFPE rather
than a wrong answer.

Demonstrated rather than inferred, by poisoning the struct with
`memset(&ofDataDelayed, 0xFF, sizeof(ofDataDelayed))` so it does not depend on
stack luck. Same build, one variable:

| gate | result |
|---|---|
| `flowDataToFuse &&` present | `Copter.OpticalFlowFocusHeight` passes, ~30 s |
| absent | `_sig_fpe (signum=8)` -> `SelectFlowFusion` at `AP_NavEKF3_OptFlowFusion.cpp:61` |

Master does not trip this on Copter: the only pre-existing read of the struct
(`MAX(ofDataDelayed.flowRadXY[0], flowRadXY[1]) > _maxFlowRate`, at
`AP_NavEKF3_OptFlowFusion.cpp:107`) sits behind
`_flowUse != FLOW_USE_TERRAIN` in a `||` chain, and `EK3_FLOW_USE` defaults
to 1 there.

**Zero-initialising the struct is the wrong fix, and was tried first.** `{}`
silences the crash but converts the UB into a deterministic fabricated
measurement: `MAX(0,0) > _maxFlowRate` is false, so `cantFuseFlowData` becomes
false where garbage would usually have made it true, and
`EstimateTerrainOffset` then fuses an invented zero flow rate into
`terrainState` whenever a rangefinder sample arrives without a flow one. That
path is live by default on Plane, where `EK3_FLOW_USE` defaults to **2**. The
fix shipped is the `flowDataToFuse` gate; the `{}` was reverted before the
branch was pushed a second time.

**Split out as #34305 on 2026-09-05:** line 107 reads the same uninitialised
struct. It turned out to need only a rangefinder, not a flow sensor, so any
Plane with one fitted is exposed for most of every takeoff and landing. Fixed
there by gating `cantFuseFlowData` on `flowDataToFuse`. See `../34305/`.

**Also unexplained:** the report was of four crashed tests, but CI was green
on all 30 checks at `7d8ec8f344` and neither analysis repo records an FPE, so
that run came from somewhere else. If the test names were all Copter it is the
line 61 crash fixed here; if any were Plane it points at line 107 instead, and
that becomes urgent rather than a follow-up.

## Gotchas worth remembering

Adding `minHeight` to `log_ROFH` without updating the `"ffffIffffB"` format
string made the binary refuse to boot with `Config Error: Log structures
invalid`. It surfaced as autotest failing with "Failed to set RC values" and
as every ad-hoc SITL probe reading nothing, which looked like a broken
plumbing chain for some time. The format string, the field-name list, the
units and the mult strings all have to grow together.

A DAL record written with `WRITE_REPLAY_BLOCK_IFCHANGED` from a push-based
sensor callback needs its record count checked in a real log, with the feature
configured and at its default, and in a *second* log in the same power cycle.
The code is correct, the autotest passes, and the field is simply absent.
Counting records is what caught it; reasoning about `IFCHANGED` did not.

`ArduCopter`'s autotest `takeoff()` helper documents the trap the test hit:
"in a manual-throttle mode such as STABILIZE the vehicle climbs fast and can
blow way past altitude_min... If your test cares about the altitude the
takeoff finishes at, take off in GUIDED."

## Autotest note

`Copter.OpticalFlowFocusHeight` climbs in ALT_HOLD, because flow is not
healthy while stationary on the ground, then descends to the test altitude in
GUIDED, which holds it. The old RC descent flew through its target by an
amount that depended on the speedup; the guided version held 2.00-2.01 m
across all three arms and all runs.

The measurement window is deliberately back in ALT_HOLD. A position-controlled
mode would fly the phantom velocity away instead of leaving it in the
estimate, which removes the very thing the test is reading.

## Relationship to #33484

Both branches add a field to `of_elements` and extend `writeOptFlowMeas`, so
whichever merges second needs a small rebase. Otherwise independent and
reviewable in either order.

Two commits are the same patch on both branches under different SHAs, so a
rebase will drop them by patch-id but they are not literally shared commits:

| patch | on #33484 | on #34292 |
|---|---|---|
| `SITL: add SIM_FLOW_OFS optical flow rate offset for fault injection` | `9d8e218d67` | `25c7364cb5` |
| `AP_OpticalFlow: apply SIM_FLOW_OFS offset to the SITL flow rate` | `2e02161d1a` | `d70cb7a058` |

Whichever lands second needs them dropped. This is noted in #34292's PR
description and in `../33484/split-and-quality-gate.md`.

### Split out as #34533 (2026-09-29)

At the 2026-09-23 dev call the SITL changes were asked to be split out. The
pair is now PR #34533 (branch `pr-sitl-flow-ofs`, head `c70437775c`, opened
2026-09-29). #34292 (`b03e0fd0f9`, `f859564647` at `2714d632d1`) and #33484
still carry them, patch-identical, until #34533 merges; then both drop them.

## Reproduce

The SITL arms, from an ArduPilot checkout on `pr-flow-hgt-min`:

```
./waf configure --board sitl && ./waf copter
Tools/autotest/autotest.py test.Copter.OpticalFlowFocusHeight
```

It leaves three flight logs in `logs/`, one per subtest in order
(`FLOW_HGT_MIN` 3.0, 0, 1.0). Each is identifiable by its first
`PARM FLOW_HGT_MIN` value, and the injection window by the `PARM
SIM_FLOW_OFS_X` transitions to 1.0 and back to 0.

`data/ab-2026-09-05/*.csv` holds `XKF1` core 0 (`t_s,VN,VE,alt_m`) extracted
from those logs at head `84ec31a99d`, with the injection window in the header
comment. The full BINs are about 41 MB and are not committed; the CSVs are
44 KB and carry everything the figure needs.

```
python3 plots/make_plots.py
```

The replay-record checks:

```
Tools/autotest/autotest.py test.Copter.Replay
```

For the two-logs-in-one-power-cycle case there is no committed test. It was
reproduced with a throwaway autotest that armed, flew, disarmed, stopped
logging with a MAVLink `log_request_data` (which calls `stop_logging()`), then
armed and flew again, and counted `ROFM` records per log.

## Zero became discard (2026-09-10, `c08eaf0e43`)

tridge, inline on 2026-09-09: "is zero right? if we're actually moving that
seems like a bad idea", then "possibly just set `flowDataToFuse = false`?".
Done at `c08eaf0e43`: the two `zero()` calls are gone, `flowDataToFuse` is
cleared instead and passed into `EstimateTerrainOffset()`, where
`cantFuseFlowData` now opens with `!flowDataToFuse`.

That one change also closed the terrain leak the flag had been added for, and
a pre-existing one beside it. `EstimateTerrainOffset()` is entered on
`rangeDataToFuse` alone - which is exactly the Plane approach case - so gating
only the call left the zero reaching `terrainState` anyway. `!flowDataToFuse`
is additionally a flow-**availability** check, because a failed `recall()`
leaves the flag false, so a never-recalled sample can no longer be fused as a
deterministic zero either.

**What it costs, and what is not measured.** Discarding is not neutral where
zeroing was not. A zeroed sample was fused, which kept `prevFlowFuseTime_ms`
alive; a discarded one is not fused at all, and at 5 s without a flow fusion
`flowFusionTimeout` fires (`AP_NavEKF3_Control.cpp:308`, acted on at `:315`)
and the filter drops to constant position. The next consequence after that,
`attAidLossCritical`, is bounded by `tiltDriftTimeMax_ms` at 15 s
(`AP_NavEKF3.h:493`), so 5 s is the binding one.

The defence, recorded in `3ff05c761a`'s commit message and the test comment,
is that a realistic `FLOW_HGT_MIN` is passed through in well under 5 s, and
that the autotest only sees the fallback because it holds the floor far above
any real sensor to keep it active long enough to measure. That is reasoning,
not a measurement: **no run establishes the dwell time below a realistic floor
on a real approach.** It is the obvious thing to measure next, and it is the
one place where the flown behaviour and the head's behaviour genuinely differ -
log67 flew the zeroing version.

Tier 3, derived from the source and the timeout constants, not measured.

## Automated round of 2026-09-10, triaged at `a204212074`

The round was taken at `337cf08df6` and posted 15:43Z. Four of the commits on
the branch are dated after it: `c08eaf0e43` has a commit date of 18:37Z, nearly
three hours later. So the round describes code that had already moved by the
time anyone read it, while all three of tridge's inline threads were answered
at 18:41Z and the top-level review comment was not.

Answered on the PR on 2026-09-11 with the triage below, plus the discard cost
recorded in the section above, which the round did not raise.

| finding | state at `a204212074` |
|---|---|
| BUG: terrain withhold bypassed when range data arrives in the same cycle | Fixed, `c08eaf0e43`. The fix is the one the round proposed - OR the flag into `cantFuseFlowData` rather than gating the call - and also tridge's own inline suggestion |
| ISSUE: range-only calls fuse fabricated zero flow (pre-existing) | Closed by the same change; `!flowDataToFuse` is the single availability check the round asked for |
| `LOG_ROFM_MSG` mid-enum | Fixed, `da78928a9b`; ROFM sits after RTER. Answered inline with the FMT-table numbers |
| No test coverage for the terrain path | Still true. Copter defaults `EK3_FLOW_USE` to 1, so no Copter test reaches the terrain-flow branch |
| peterbarker's CHANGES_REQUESTED still open | His six inline comments all have replies from 2026-09-05; withdrawing the review is his call |

The round's two self-corrections are worth keeping because they stop the
same suggestions coming back: the earlier claim about uninitialised
`flowRadXY` is wrong, `Vector2`'s default constructor zeroes both components;
and fixing the terrain leak does **not** make the parameter a no-op on Plane,
because withholding an unusable terrain-flow observation is itself an effect.

## Terrain path now has a test (2026-09-12)

Closes the one open item from the triage table above: "No test coverage for the
terrain path - still true."

`FlowHeightMinTerrainPath` sets `EK3_FLOW_USE = 2`, `FLOW_HGT_MIN = 5`, and
`WP_SPD = 12` so the vehicle clears the terrain estimator's 5 m/s floor, then
flies a guided leg at 3 m and another at 15 m. The observable is `XKF5.AFI`,
`auxFlowObsInnov.length()*1000`, which `EstimateTerrainOffset()` writes only on
the flow-fusion branch (`AP_NavEKF3_OptFlowFusion.cpp:209`).

| build | AFI below FLOW_HGT_MIN | AFI above |
|---|---|---|
| head | **0** | 62 |
| `!flowDataToFuse` removed from `cantFuseFlowData` | **2462** | - |

The high-leg assertion is what keeps it honest: a rig that never fuses terrain
flow would also read zero on the low leg, so the test requires the high leg to
be non-zero before the low-leg zero means anything.

The unfocused sample's innovation is about 40 times the focused one, which is a
useful number to have when arguing why the withhold exists at all.

Guided position targets rather than RC, per peterbarker's comment on the other
test in this PR. Note for future work: `fly_guided_move_local` silently
reported arrival without moving the vehicle in one run on #33568; this test uses
`send_position_target_local_ned` plus `wait_groundspeed`, which cannot report a
leg as flown when it was not.

## The stuck flow landing, and what FLOW_HGT_MIN does about it (2026-09-16)

Two SITL sightings on unrelated branches: #34380's removal branch (60 m flow
climb, LAND, never disarmed, 1.4 m touchdown position step, 30 deg lean on
the ground) and #33498 round 1 (LAND with a flow scale error, 30 deg roll held
on the ground). Question: is a phantom flow velocity at touchdown the cause,
and does this PR's floor fix it?

### Reproducer

SITL, tier 2. #34380's removal stack (`dc841b8fd1`, on #33585 `e18c7d6fc3`)
plus local probe commits (`probe.diff`: a PRFL dataflash message per flow
fusion call with innovations, per-axis test ratios, measured flow, EKF HAGL,
range, range age and position/velocity sigma, and an autotest knob set).
Flow-only copter, no GPS, `EK3_OPTIONS` 32 (bit 5), SITL analog rangefinder
(`RNGFND1_MAX` 40, `RNGFND1_MIN` 0, `RNGFND1_GNDCLR` default 0.10), default
`AVOID_ENABLE`. Take off in ALT_HOLD to 5 m, LOITER 10 s, full climb to 60 m,
hold 25 s, LAND, `SIM_WIND_SPD` 6 (runs vary turbulence 1 and direction 0, 45,
90, 135). About 8 s of wall time per run.

It is not minimal in the sense of short: with the same wind, climbs of 5, 20,
35 and 45 m all disarmed 2 s after touchdown, and a pilot reposition in LAND
released at 0.1-0.3 m (touchdown speed 0.18 m/s, 5 m climb, with or without
wind) also disarmed. Two things separate the stuck runs:

| climb | touchdown speed | position sigma 0.5 s before touchdown | outcome |
|---|---|---|---|
| 5 m | 0.02 m/s | 2.2 m | disarmed |
| 45 m | 0.08-0.09 m/s | 31 m | disarmed |
| 60 m | 0.11-0.27 m/s | 45-48 m | stuck |

Velocity sigma was 0.06-0.07 m/s in all of them. Position sigma grows through a
long flow-only flight; the 60 m climb goes above the 40 m range, which only the
bit-5 stack can navigate. An in-range 25 m flight held 120 s (sigma 34 m) with
a 0.18 m/s touchdown also disarmed, on the removal branch and on master alike,
so the above-range flight is part of the recipe, not just flight time.
`AVOID_ENABLE 0` stuck 2 of 3, so avoidance is not a factor; the earlier 4 of 4
disarms with it off were windless runs.

### Where the step starts

Per-sample PRFL at touchdown (stuck run `a_w6_c60_r2`, removal branch):

- rangefinder reading 0.17 and 0.13 m: measured flow 1.25 rad/s, innovation
  -0.15, test ratio 0.02. Normal.
- rangefinder reading below the 0.10 m ground clearance, EKF range clamped to
  `rngOnGnd` 0.10 while the SITL sensor range goes to zero: measured flow
  2.53 rad/s, innovation -0.87, test ratio 0.59, **fused**, about 0.16 s before
  touchdown.
- on the ground: SITL flow computes `v / range` with range near zero, so
  sub-millimetre motion reads as rad/s (and exactly zero height gives zero
  flow). Innovations of 0.9 to 1.6 rad/s are fused or rejected per axis over
  the next second, the EKF position walks 1.1-13.6 m against truth (5 stuck
  runs), and the roll/pitch demand reaches 30 deg within about 1 s, which holds
  `large_angle_request` and resets the land detector.

So the phantom starts below `RNGFNDx_GNDCLR`, not below `RNGFNDx_MIN`: SITL's
analog rangefinder reports Good all the way to 0, with the range age 0-50 ms.
The SITL flow near-zero-range amplification is a model feature, but a real
sensor below its focus height also reports non-motion, which is this PR's
premise.

### Variants (5 runs each unless stated)

| variant | disarmed | large innovations fused near touchdown | lean on ground |
|---|---|---|---|
| (a) removal branch, no #34292 | 0 of 5 | yes | 30 deg |
| (c) + #34292, `FLOW_HGT_MIN` 0 (default) | 0 of 5 | 1-7 per run | 30 deg |
| (b) + #34292, `FLOW_HGT_MIN` 0.3 | **5 of 5**, 2.0-2.1 s after touchdown | 0 | 0.9-4.3 deg |
| (e) as (b), `RNGFND1_MIN` 0.2 set in flight | 3 of 5 | 2-4 in every run | 30 deg in the 2 stuck |
| (f) as (e), gate freshness 500 ms -> 5000 ms (`stale5s.diff`) | **5 of 5** | 0 | 1.4-2.5 deg |

0.3 m was chosen above both `RNGFND1_MIN` (0 here) and the 0.10 m ground
clearance where the phantom starts, and is crossed in about 0.6 s at land
speed, well inside the 5 s flow fusion timeout. #34292's own commits were
cherry-picked onto the removal base; its last autotest commit `0374a23d84`
conflicted and was skipped, no C++ was skipped.

(e) is the realistic rangefinder: below 0.2 m it goes OutOfRangeLow, the last
Good reading freezes (0.279 m in `e_hm03_rmin02_r1`), and the gate keeps
discarding while the reading is under 500 ms old. At touchdown the age reaches
500 ms, the gate switches off, and ground flow is fused again (innovations
1.27, -0.86, -0.63 in that run). This is the staleness check the parameter
description already warns about, and it lands exactly on the touchdown.

### Master

`b2b1b3d279` plus the probe, in-range scenarios only, because master caps the
climb and has no above-range flow navigation: 25 m held 60 s in 6 m/s wind (3
of 3 disarmed), 25 m held 120 s with a 0.18-0.19 m/s touchdown (3 of 3, lean up
to 13.9 deg), 10 m held 240 s with `FLOW_FXSCALER` 200 and a reposition (2 of 2;
a third run failed in the harness before landing). The phantom innovations are
there on master too (1-4 fused above 0.5 rad/s per run), but no master landing
stuck in 8 measured runs. So the phantom is pre-existing; the stuck landing was
only reproduced after the above-range flow flight that #33585 and #34380 make
reachable. Not established whether a longer or faster master flight sticks.

### Conclusions and recommendation

- Mechanism: tier 2. Fused phantom flow at and after touchdown, below the
  ground clearance, moves a position estimate whose sigma has grown to tens of
  metres; the position controller cannot correct it on the ground, winds the
  lean past 15 deg and the land detector never completes.
- This PR fixes the reproducer, but only with `FLOW_HGT_MIN` set above the
  ground clearance (default 0 does nothing), and only while the rangefinder
  keeps reporting. With a rangefinder whose minimum is above the ground, the
  500 ms freshness check turns the gate off at touchdown and 2 of 5 still stuck.
- What should change, in order: (1) the gate should keep acting when the range
  finder has dropped out low rather than switching off after 500 ms - the 5 s
  window is the measured form, a narrower one (keep discarding while the last
  Good reading was below the floor and no newer reading exists, or while the
  vehicle is landing) is not measured, and the 5 s window's in-flight side
  effects are unmeasured (tier 3); (2) #34380's description should state the
  landing exposure and point at `FLOW_HGT_MIN`; (3) whether `FLOW_HGT_MIN`
  should default to a small non-zero value just above the default ground
  clearance is a maintainer decision - sensors do not share a focus height,
  which is why the default is 0, but the landing failure is at the ground
  clearance, not at the focus height.

Data in `data/flow-landing-2026-09-16/`: `c_hm0_r2` (default 0, stuck),
`b_hm03_r2` (0.3, disarmed), `e_hm03_rmin02_r4` (0.3 with `RNGFND1_MIN` 0.2,
stuck), `probe.diff`, `stale5s.diff`, `run_fl.sh`, `analyse_fl.py`,
`dump_window.py`. Branches are local only (`fl-control`, `fl-hgtmin`,
`fl-hgtmin-stale5s`, `fl-master`).

## The hold and the ground clearance floor (2026-09-16, later)

All three recommendations above done on `pr-flow-hgt-min`, local and unpushed,
five commits on `0374a23d84`:

| commit | what |
|---|---|
| `48c843a5ce` | AP_NavEKF3: hold optical flow off below FLOW_HGT_MIN after range dropout |
| `0ce208012c` | autotest: check flow stays discarded on a landing below RNGFND1_MIN |
| `837c7e1fbe` | AP_NavEKF3: skip the flow focus height hold without any range sample |
| `d83c4a9559` | AP_NavEKF3: discard optical flow at the range finder ground clearance |
| `6f1d116306` | AP_OpticalFlow: describe the FLOW_HGT_MIN hold and ground clearance floor |

`837c7e1fbe` fixes a regression `48c843a5ce` introduced: with no range sample
ever recalled, the carried height was the vertical position alone, so a vehicle
with `FLOW_HGT_MIN` set and no range finder would hold flow off near the origin
height. Derived from the source, not measured: a flow-only copter with no range
finder cannot arm in this harness ("Failed to get EKF.flags=271").

### The gate

`AP_NavEKF3_OptFlowFusion.cpp` at `6f1d116306`:

- `:59-61` record the tilt-corrected range and the vertical position whenever a
  range sample is recalled (`rangeDataToFuse`), and that one has been.
- `:69` the floor is `MAX(FLOW_HGT_MIN, rngOnGnd + 0.05)`.
- fresh range (under 500 ms, as before): discard below the floor.
- stale range, `:79-85`: carry the last sample forward by the height change
  since. A hold starts only on a descent through the floor (the previous check
  was above it), and then lasts while the range finder reported
  OutOfRangeLow in the last 500 ms (`AP_NavEKF3_Measurements.cpp:46`, stamped
  from `AP_DAL_RangeFinder::Status`, so it replays) or the carried height stays
  below the floor.
- ends: a fresh sample above the floor; the carried height back above the floor
  with no OutOfRangeLow; `takeOffDetected` clearing on the ground (disarm on
  Copter).

How it tells the cases apart (read from the source): `readRangeFinder()` at this
head stores only `Good` samples, so OutOfRangeLow and a dead sensor both leave
`rngValidMeaTime_ms` stale and `rangeDataDelayed` at its last value. The status
separates low from lost; the carried height separates a sensor lost at height
(carried height stays high) from one lost near the ground. Out of range high
leaves the last sample near the maximum. A vehicle below the floor at takeoff
does not start a hold from OutOfRangeLow alone, because there has been no
descent through the floor.

#### Superseded 2026-09-17 by a SITL run (the traverse repro in round 3 below)

"The carried height separates a sensor lost at height (carried height stays
high)" is true only over flat ground. Over ground that falls away the carried
height reads the old ground: climb to 30 m above an 8 m range finder, fly 1 km
over ground falling 13 m, descend, and the hold starts at 13.1 m true height
with the carried height at 0.24-0.27 m (range 266 s old), holding flow off up
to 31 s. The paragraph above was an inspection claim, not measured; it is left
in place because it is still what happens over flat ground. The 5 s bound in
round 3 is the fix.

### In-flight side effects, SITL, master-based

Probe branches `fl34292-old` (`0374a23d84`) and `fl34292-new` (`48c843a5ce`),
each plus a local PRFG dataflash probe. Flow-only copter, analog range finder.
"Held" counts samples the new hold discarded with a stale range; the old gate
has no hold to count, so compare fused counts.

| scenario | old: flow fused | new: flow fused | new: held with stale range | outcome |
|---|---|---|---|---|
| out of range high: `RNGFND1_MAX` 3, climb to 8 m, 20 s, back down (`FLOW_HGT_MIN` 1.0, `AVOID_ENABLE` 0) | 486 | 487 | 0 | same |
| range finder lost at 5 m (orientation changed), 20 s (`FLOW_HGT_MIN` 1.0) | 284 airborne | 301 airborne | 0 airborne | same in the air; LAND below 0.3 m true height fused 27 old, 0 new (held 191) |
| hover 1.1 m, `FLOW_HGT_MIN` 1.0, `SIM_SONAR_RND` 0.3 | 348 | 342 | 0 | same (fresh discards from noise on both) |
| dip: hover 3 m, 8 s at 1.5 m, back to 3 m (`FLOW_HGT_MIN` 2.0, `RNGFND1_MIN` 0) | stopped aiding 1.5 m, restarted at 2.20-2.32 m | stopped aiding 1.5 m, restarted at 2.18-2.42 m | 0 | same |
| dip, `RNGFND1_MIN` 1.7 set in flight | **never stopped aiding: 88 unfocused samples fused below the floor** | stopped aiding at 1.5 m after 5 s, restarted at 2.08-2.20 m | 624 | old gate released below the range finder minimum, the defect |

The lost-at-height row is the one behaviour change in flight: once the carried
height says the vehicle is below the floor, flow near the ground is discarded
with a dead range finder, where the old gate fused it. Disarm time was the same
(12.6 s). Single runs per cell, deterministic flights.

### The landing test

New subtest of `OpticalFlowFocusHeight` (`Tools/autotest/arducopter.py:4527`):
`FLOW_HGT_MIN` 0.3, take off, raise `RNGFND1_MIN` to 0.2 in flight (SITL's range
finder reads 0 m on the ground, so a minimum above it would stop arming on
flow), LAND, require disarm and zero changes in XKF5 `FIX/FIY/NI` from the
first RFND OutOfRangeLow to disarm (they change only when flow is fused).

| build | runs | updates from range low to disarm (about 2.5 s) | result |
|---|---|---|---|
| `0ce208012c` | 4 | 0, 0, 0, 0 | pass |
| `6f1d116306` | 1 | 0 | pass |
| `0ce208012c` with `48c843a5ce` reverted | 3 | 19, 19, 20 | fail |

Deterministic in these runs (0 flakes in 8). Disarm alone does not
discriminate on master-based code: master's in-range landings disarm (8 of 8
above), which is why the assertion is on fusion.

On the #34380 stack with the hold, `FLOW_HGT_MIN` 0.3 and `RNGFND1_MIN` 0.2
(variant (e) above, which stuck 2 of 5 without the hold): 5 of 5 disarmed 2.1 s
after touchdown, no innovation over 0.5 rad/s fused, ground lean demand 1.6-2.9
deg.

### The default

Why it was 0, answered:

- tridge's automated rounds: "default 0 = disabled, so nothing changes on
  upgrade". That stays true of `FLOW_HGT_MIN` itself, which is still 0.
- this record's "Default" section: sensors do not share a focus height, and the
  flown 0.1 m was a property of that range finder, not a safe global value.
  Also still true; that is why a focus height is not guessed.
- the 2026-09-12 round's note that latching on a stale range "could withhold
  flow indefinitely": the hold is bounded by a fresh sample, the carried height
  and takeoff detection, and only a descent through the floor starts it.
  **Superseded 2026-09-17:** the carried height is not a bound when the ground
  under the vehicle has changed; the 2026-09-12 concern was right. See round 3
  below: the hold now trusts a carried height for 5 s only.

What changed the answer: the landing failure is not at a focus height. It
starts where EKF3's range clamp bites, at the range finder ground clearance, and
it continues on the ground until disarm. So the default is a floor tied to
`rngOnGnd` (`MAX(RNGFNDx_GNDCLR, 0.05)`) plus 5 cm, always on, and
`FLOW_HGT_MIN` only raises it. It does change behaviour on upgrade, in the last
5 cm of a landing and on the ground until disarm, and the tests below are the
evidence that nothing else moves.

The two framings, #34380 stack, stuck-landing repro (60 m flow climb, LAND, 6
m/s wind), no user settings:

| build | ground clearance | disarmed | innovations over 0.5 rad/s fused near touchdown | ground lean |
|---|---|---|---|---|
| no floor, `FLOW_HGT_MIN` 0 (variant (c) above) | 0.10 | 0 of 5 | 1-7 per run | 30 deg |
| A: `FLOW_HGT_MIN` default 0.15 | 0.10 | 5 of 5 | 0 | 1.5-2.5 deg |
| B: floor at ground clearance + 0.05 (chosen) | 0.10 | 5 of 5 | 0 | 1.2-3.6 deg |
| A | 0.30 | 3 of 3 | 2 per run | 6.0-13.2 deg |
| B | 0.30 | 3 of 3 | 0 | 1.8-2.5 deg |

A fixed default sits below the clamp on any airframe whose ground clearance
exceeds it; B follows the airframe. The 5 cm margin comes from the stuck runs:
samples at range readings of 0.13-0.16 m had innovations of 0.15 rad/s or less,
the first bad one arrived at the clamped 0.10 m.

Normal flow behaviour at `6f1d116306` plus a local SITL port switch only
(`fl34292-final`), all pass: OpticalFlowFocusHeight (with the landing subtest),
FlowHeightMinTerrainPath (the `EK3_FLOW_USE=2` terrain path Plane defaults to:
low leg AFI max 0, high leg 62), OpticalFlow, OpticalFlowLimits,
LoiterNoCompassYaw, OpticalFlowCalibration, Replay. Copter and plane build.

Model caveat: SITL's flow sensor sits at ground level when landed, so its rates
go to v/0 at touchdown and the phantom is larger than on a real vehicle, whose
flow sensor stays at its mounting height. The flight evidence for the real
near-ground phantom is the focus-height log above, not this.

Open for the push: `6f1d116306`'s subject is 73 characters (gate note), and
`48c843a5ce`'s message quotes the #34380-stack landing numbers without saying so;
both are for the rewrite at push time.

### Pushed and answered (2026-09-16)

Fast-forward push `0374a23d84` -> `29cfdb6ddc`, four commits, tree
byte-identical to the local `6f1d116306`:

| measured on | pushed as |
|---|---|
| `48c843a5ce` + `837c7e1fbe` the hold after range dropout (no-range-sample skip folded in) | `8f736ce1f0` |
| `0ce208012c` landing subtest in OpticalFlowFocusHeight | `5aeccff68e` |
| `d83c4a9559` the ground clearance floor | `8325d8d337` |
| `6f1d116306` parameter description, subject shortened | `29cfdb6ddc` |

The hold and floor commit messages now say their landing numbers were taken
after a flow flight above the rangefinder range with the height limit removed
(#34380), which is what makes that flight reachable. PR body: the "Defaults to
0, off" paragraph replaced with the floor, the hold and FLOW_HGT_MIN raising
the floor. Reply posted 21:40Z
(https://github.com/ArduPilot/ardupilot/pull/34292#issuecomment-5704968854)
with the variant table, the hold, the default decision answering the earlier
review's reasons, and the SITL flow sensor caveat. `AIReview` and `DevCallEU`
are on.

Still open from the 2026-09-12 automated round and not addressed in this push:
the no-hysteresis note at the floor, the ROFM units note, the wiki note, and
the test message `high and len(high)` at `Tools/autotest/arducopter.py:15167`,
which raises TypeError instead of the intended NotAchievedException when
`high` is empty (one-line fix, `len(high)`).

## Round 3: rebase, the staleness bound, and the review items (2026-09-17)

Local branch `pr-flow-hgt-min-rebased` at `d8646651c2`, 17 commits on
upstream master `af8525911b`, not pushed. The pushed `pr-flow-hgt-min`
(`29cfdb6ddc`, 21 commits) is untouched. It was built by cherry-picking; no
rebase, reset or amend. Two intermediate local builds of the same tree
(`b074c1e98c`, `e7bc82096a`) were renumbered only to rewrap one message and
shorten three subjects, and each was checked by an empty `git diff`, so tests
run on them count for `d8646651c2`.

Answering the AP-Review round of 2026-09-16 23:27Z at `29cfdb6ddc` (REQUEST
CHANGES), plus peterbarker's "Just remove = 0.0", rmackay9's HAGL question
and tridge's flowDataValid question. Nothing posted yet.

| new | pushed commits it carries | what changed |
|---|---|---|
| `faf196c7f8` | `7a21adc9b7` | - |
| `5ff8e6d955` | `6cc360296e` | - |
| `7ab39bbf9e` | `8f9cc3def6` | subject shortened |
| `a5fc1f5613` | `1d611f8200` + `da78928a9b` | ROFM at the end of the list; HgtMin units `m`/`0`, @Field gives the unit; no `minHeight` default |
| `55974f2bb8` | `0fe236c37d` | no default |
| `6a7ca4e6d8` | `b663d6a39e` + `c08eaf0e43` | zero and discard folded into one "discard" commit; no defaults |
| `ffd889251e` | `fce7aeb7cd` | no default |
| `4df235f773` | `381f63065f` + `1059db3b0f` + `7719b7e78c` | parameter description fixups folded |
| `3905197b1d` | `d840c82089` | moved after the signature chain |
| `0629e79be5` | `c26e69f3f7` + `3ff05c761a` + `a204212074` | test note and the Replay FLOW_HGT_MIN folded |
| `7dfa4fd76a` | `0374a23d84` | `len(high)` (was a TypeError); AFI comment; master conflict (adjacent new test) resolved keeping both |
| `165624875d` | `8f736ce1f0` | 5 s bound; carry used while fresh too; out of range low time per range finder; `flowFocusAbove` removed |
| `f484800eac` | `5aeccff68e` | landing subtest sits armed on the ground about 12.5 s |
| `abf88bed84` | `8325d8d337` | resolved onto the new gate |
| `024a434b71` | `29cfdb6ddc` | description covers the bound |
| `eebffab54b` | new | RNGFNDx_GNDCLR description names the flow floor |
| `d8646651c2` | new | old-range subtest |

Without the defaults, `a5fc1f5613`, `55974f2bb8`, `6a7ca4e6d8` and
`ffd889251e` do not build alone (measured: `./waf copter` at each commit).
The DAL and the estimators call each other, so no per-subsystem order
compiles. Every other commit builds. Upstream took the same shape for
heightOverride, `5d3e636d71`..`abcacec25f`. Mechanical gate at the tip: 0
findings above note after the subject and wrap fixes.

#### Superseded 2026-09-29 by `2714d632d1`

The `minHeight` argument of `writeOptFlowMeas` has a `= 0` default again in
`AP_DAL.h`, `AP_NavEKF2.h`, `AP_NavEKF3.h` and `AP_AHRS.h`, so the four
commits above (now the DAL, EKF2, EKF3 and AHRS commits) build alone.
Measured: all 20 commits build. This reverses the "no default" column of the
table above, which followed peterbarker's "Just remove = 0.0"; the table is
left as it was built. A reviewer may ask why the default is back: the answer
is bisectability, and it is `= 0`, the heightOverride convention, not
`= 0.0`.

#### Superseded 2026-10-11: "all 20 commits build" was copter only

Replay was never built per commit. Built on 2026-10-10 at `5240bea63a`,
`tool/Replay` fails at cb90789621 (the EKF2 and EKF3 `writeOptFlowMeas()`
calls in `AP_DAL::handle_message(ROFH)`) and at c6b3a151bc (the EKF3 call),
the commits that were e1cad3f6a5 and 438e9b46d6 before the squash; copter
built at all 17. See the round of 2026-10-11.

### The staleness bug, reproduced

SITL on the #34380 stack (the flight needs the height limit removed),
flow-only copter, 8 m analog range finder, CMAC terrain, `FLOW_HGT_MIN` 0.3.
The local StaleHoldProbe climbs to 30 m, flies GUIDED 1 km at bearing 30 deg,
where the ground falls about 13 m, descends to 0.25 m by the EKF, hovers 20 s
and LANDs. Gate as pushed (`29cfdb6ddc`):

| run | first false hold | carried height | last range, age | longest hold above 1 m true | aiding |
|---|---|---|---|---|---|
| r0 | 13.12 m true | 0.27 m | 7.91 m, 265.7 s | 30.9 s | stopped every 5 s |
| r2 | 13.14 m true | 0.24 m | 7.91 m, 266.4 s | 31.3 s | stopped every 5 s |

r1 stalled in SITL and is not counted. LAND after the traverse does not disarm
in this rig. The vehicle sits at 0.56 m true height on the terrain, a SITL
terrain artefact, so near-ground cases were measured on flat ground instead.

### Options (tier 2, one run per cell unless stated)

| gate | traverse | 1 s out of range low injected at the low hover | range finder killed at 0.6 m in LAND (flat) | killed at 5 m, then LAND (flat) |
|---|---|---|---|---|
| as pushed | holds, above | not run | 5 fused below 0.3 m true, then held | 0 fused, held |
| (a) out of range low to start | 0 held above 1 m | 32.8 s hold, aiding stopped every 5 s | 28 fused | 27 fused |
| (b) carried height valid 5 s | 0 held | 0 held | 4 fused, then held | 28 fused |
| (a)+(b) | 0 held | 0 held | 27 fused | 27 fused |
| final (b + carry while fresh + per-sensor time, no `flowFocusAbove`) | 0 held (2 runs) | 0 held | 1 fused, then held | 28 fused |

27-28 matches the pre-hold gate's 27 from round 2. In one final run and one
injection run, 6-7 held rows sit at 3.5-7.3 m true height. Both are the SITL
terrain collision: true height went to -9 m in one sample and the range read
0, so these are not gate faults.

Chosen: (b). (a) alone fails the injection. (a)+(b) differs from (b) only by
refusing starts without out of range low. That loses the hold for a range
finder lost within 5 s of the floor, and for drivers that map a lost return
to out of range high (Benewake, LightWare: derived from the driver source, not
measured on hardware).

### Carry while fresh (new, tier 2)

The 500 ms fresh path compared the last recalled range. That range lags
behind the median of three, so the carried height is now used there too.

- ALT_HOLD touchdown at about 2.5 m/s, subtest rig: without the carry, 4, 4
  and 5 XKF5 flow updates after out of range low (3 runs); with it, 0, 0, 1,
  0, 0 (5 runs).
- Stuck-landing repro, RNGFND1_MIN 0.3 (5 runs): fused below the 0.15 m floor
  2-3 on (b), 2 on final-without-carry, 1-2 with carry. Innovations over
  0.5 rad/s near touchdown: 2 of 5 runs had one on (b), 0 of 5 with carry.

### Tests at the tip (fl34292-test worktree, plus the local serial port switch)

- OpticalFlowFocusHeight 5 of 5 pass:
  - landing subtest: about 12.5 s armed on the ground after out of range
    low, 0 updates;
  - old-range subtest: 83 updates in 8.4 s.
- Mutants (landing subtest measured at `27eb15bf9b`, same gate):
  - bound also applied to out of range low: 74 updates, fail;
  - hold reverted: 118, fail;
  - no 5 s bound: old-range subtest 0 updates, fail (2 of 2).
- FlowHeightMinTerrainPath (AFI low 0, high 62), OpticalFlow, OpticalFlowLimits,
  LoiterNoCompassYaw, OpticalFlowCalibration, Replay (155 s) all pass. Copter,
  plane and Replay build.

Stuck-landing repro (60 m flow climb, LAND, 6 m/s wind at 90, 90 turb 1, 45,
135, 0 deg), final gate on the #34380 stack:

| settings | disarmed, after touchdown | innovations over 0.5 rad/s fused | ground lean |
|---|---|---|---|
| FLOW_HGT_MIN 0.3, RNGFND1_MIN 0.2 | 5 of 5, 2.1-2.2 s | 0 | 1.3-3.8 deg |
| RNGFND1_MIN 0.3 (floor 0.15) | 5 of 5, 2.1 s | 0 | 1.0-5.1 deg |
| no settings | 5 of 5, 2.1 s | 0 | 0.6-4.0 deg |
| RNGFND1_GNDCLR 0.3 (3 runs) | 3 of 3, 2.0-2.1 s | 0 | 2.1-3.4 deg |

### Low hover and hysteresis (tier 2)

Local LowHoverProbe: GUIDED hover for 15 s, `SIM_BARO_RND` 0,
`SIM_SONAR_RND` 0.05 (uniform +/-5 cm). "Fused" counts flow samples, about 153
in the window.

| gate | GNDCLR 0.10 (floor 0.15): 15 / 18 / 20 cm fused | transitions | GNDCLR 0 (floor 0.10): 15 / 18 / 20 cm | aiding stops |
|---|---|---|---|---|
| (b) no band | 54 / 107 / 131 | 38 / 34 / 21 | 129 / 152 / 152 | none |
| (b) + release 2 cm above floor | 14 / 99 / 130 | 7 / 20 / 8 | 135 / 155 / - | 2 at 15 cm, GNDCLR 0.10 |
| (b) + start 2 cm below floor | 69 / 145 / 154 | 26 / 4 / 0 | 151 / 156 / - | none |
| final | 53 / 99 / 144 | 36 / 37 / 14 | 139 / 154 / 153 | none |

Without noise at 18 cm: 156 of 156 fused. Not adopted. A band above the floor
loses aiding in a 15 cm hover. A band below it is the floor moved down on the
way in. The chatter costs samples, not aiding.

### HAGL against the carried range (rmackay9, tier 2 plus source)

Final gate logs, HAGL is `MAX(terrainState - posD, rngOnGnd)`, no AGL KF option.

- LAND at 0.5 m/s, 18 runs over four configurations: the floor is crossed
  +0.07 to +0.12 s after truth by the carried range and +0.07 to +0.10 s by
  HAGL.
- Armed 12 s on the ground, GNDCLR 0.10:
  - HAGL 0.100-0.131, carried 0.06-0.12;
  - with RNGFND1_MIN 0.2, carried -0.006 to 0.071.
- Armed 12 s on the ground, GNDCLR 0: HAGL 0.050-0.081 against floor 0.10,
  carried 0.025-0.068.
- After the LAND runs, HAGL on the ground peaks at 0.131-0.141 across 15 runs.
- With GNDCLR 0.3: HAGL 0.333 and carried 0.31-0.32, floor 0.40.
- Noisy hover, share of rows below the floor:

  | hover | range | HAGL | truth |
  |---|---|---|---|
  | 18 cm, GNDCLR 0.10 | 35% | 0% | 0% |
  | 15 cm, GNDCLR 0.10 | 66% | 58% | 85% |
  | 15 cm, GNDCLR 0 | 11% | 0% | 0% |

- Range as the height source (`EK3_RNG_USE_HGT` 70, or `EK3_SRC1_POSZ` 2):
  HAGL still tracked, 0.174-0.226 in an 18 cm hover and 0.100-0.130 on the
  ground.
- Derived from the source, not measured: with the range stale and nav flow,
  `EstimateTerrainOffset` is not called, so HAGL is the same dead reckoning.
  terrainState is fused from flow only on the `EK3_FLOW_USE=2` path, where
  gating on it would be circular.

Note added 2026-09-29: this HAGL is `terrainState - position`, the main
filter's terrain estimate. It is a different estimator from Rishabh's AGL KF
(`EK3_OPTIONS` bit 3, `UpdateAglKf`), which was measured separately on
2026-09-29 and is in that round's rejected table.

Kept the range. The comment at `AP_NavEKF3_OptFlowFusion.cpp:54-57`
overstates both of its reasons: the first applies only to the terrain path,
and the second is true but measured harmless. The reply draft says so and
offers to reword it.

### flowDataValid (tridge, tier 2 plus source)

Set at `:40` from sample arrival (`Measurements.cpp:235`) and forced at `:51`.
Read by:

- `updateFilterStatus()` (horiz_vel, horiz_pos_rel);
- `getHeightControlLimit()` (removed by #34380);
- `getTerrainAltVariance()`.

Setting it false inside the limit does not change fusion. Latched while held:

- horiz_pos_rel true 46 of 152 samples in a 15 cm hover (148 of 148 now);
- with an EKF origin set, "EKF variance: position lost" and an EKF failsafe
  to LAND 12 s in, and EKFCHECK/EKFINAV errors while armed on the ground.

Set only on the discarded sample, the flag flickers (116 of 146). LAND results
are unchanged. Not adopted. Brief for Andy written, no drafted reply.

With the current code horiz_pos_rel stays true through a 12 s ground hold
(105 of 105). The aiding timeout restarts relative aiding every 5 s on sample
arrival. That is pre-existing.

### Measured and rejected (this round)

| change | argument for | measured | why rejected |
|---|---|---|---|
| (a) out of range low required to start the hold | a start needs the sensor to say it is low; suggested by AP-Review | a 1 s spurious out of range low after the traverse held 32.8 s | the sustain rule then carries the stale height indefinitely |
| (a)+(b) | strictest start | same fixes as (b); range finder dead at 0.6 m fused 27 where (b) held | gives up starts without out of range low that are right |
| hysteresis, 2 cm release band above the floor | stops sample-by-sample chatter (AP-Review) | 15 cm hover at the 0.15 floor: 14 of ~153 fused, aiding stopped twice | the log58-style low hover loses aiding |
| hysteresis, 2 cm start band below the floor | less chatter, more flow in a noisy hover | 18 cm: 145 fused against 107, 4 transitions against 34 | it is the floor lowered by 2 cm on the way in |
| gate on HAGL instead of the range | filters range noise (rmackay9) | 18 cm noisy hover: 0% below floor against 35%; on the ground 1-2 cm under the default floor against 3-12 cm | ground margin, same dead reckoning when stale, circular on the terrain path |
| flowDataValid false while held | tridge's reading of `:51` | EKF failsafe in a 15 cm hover and on the ground with an origin set; landings unchanged | status consumers fail with no fusion gain |
| log the hold state | AP-Review note | not built | XKF4.TS is a timeout bitmask; a new XKF5 field changes the format |

### Cross-check against the flights (2026-09-17, tier 3)

On the log67 airframe (GNDCLR 0) the default floor is 0.10 m, the flown
value, so the same samples are gated with no parameter set. The hold is inert
there while the DroneCAN rangefinder reads Good to 1 cm. The staleness bound
must not end a hold sustained by out-of-range-low, or the log65/66
floor-dwell phase re-fuses unfocused flow. Discard has not been flown; before
merge, fly a 15-20 cm hover over 10 s and an armed floor dwell over 5 s, at
default and real GNDCLR. Details in
the private analysis repo.

The bound as built satisfies the dwell constraint. The landing subtest sits
armed 12.5 s on the ground with 0 updates, and the mutant that bounds out of
range low too fuses 74.

### Open

- Push: needs a force-push grant for `pr-flow-hgt-min`, pushing
  `pr-flow-hgt-min-rebased` to it. Then post the replies, patch the body
  (Summary "zero motion", the not-flown sentence, the design paragraph) and
  refresh this record's head.
- Replay of log65/66/67 through `d8646651c2` is owed. The logs are on the
  primary machine; REPLAY_LOGS.md row not yet updated.
- Flight: a 15-20 cm hover for over 10 s, and a landing that sits armed on
  the floor for over 5 s, at default and real GNDCLR.
- Wiki page for FLOW_HGT_MIN and the floor: follow-up PR.
- tridge's thread: Andy to answer in person.

### Round 3 pushed and answered (2026-09-17)

Force-pushed `29cfdb6ddc` -> `d8646651c2` (17 commits, rebased onto master
`af8525911b`; GitHub reports it mergeable). PR body: summary says discarded
not zero-motion, testing notes the unflown discard/hold/floor and the 0.10 m
vs 0.15 m floor, description explains the carried height and its 5 s trust.
Posted 12:27Z:

- the round-3 reply to AP-Review, including the correction of the
  2026-09-16 "lost at height starts nothing" claim
  (https://github.com/ArduPilot/ardupilot/pull/34292#issuecomment-5714340890);
- peterbarker's defaults thread (https://github.com/ArduPilot/ardupilot/pull/34292#discussion_r4036797099);
- rmackay9's HAGL question, range kept with measurements and an offer to
  reword the :54-57 comment
  (https://github.com/ArduPilot/ardupilot/pull/34292#issuecomment-5714341564).

tridge's flowDataValid thread is left for Andy's own reply (tridge asked for a
non-AI reply); the facts brief was prepared locally and is not in this repo.

## Round of 2026-09-17 (AP-Review at d8646651c2), answered 2026-09-18

- Blocker, `rngOutOfRangeLowTime_ms` unguarded: guarded with
  `EK3_FEATURE_RANGEFINDER_MEASUREMENTS` (declaration and memset), and the flow
  block's `AP_RANGEFINDER_ENABLED` changed to match. Folded into the commits
  that added them. SITL copter with `define AP_RANGEFINDER_ENABLED 0`: fails at
  the old head with the CI error, builds at the new one.
- `flowFocusRngPosD` across height resets: moved by the reset step in
  `ResetPositionD()`, `ResetHeight()` and the AID_NONE entry (Codex found the
  third). Not cleared as suggested: clearing drops the landing hold on any reset
  while held on the floor. Tier 3 (exact by construction); not flown end to end.
- Out of range high sustain: named in the FLOW_HGT_MIN description, not fixed.
- The :54-57 comment reworded to the reasons in the reply to rmackay9.
- tridge's flowDataValid question: he asked for a non-AI reply. The answer is
  under "what does flowDataValue do??" above; left for Andy to post.
- New commit from the SFD refresh6 stack: flow held off counts as not ready in
  `readyToUseOptFlow()`. FlowFocusHoldAfterLanding fails without it on the
  master base ("Relative aiding restarted while held below the focus floor").
  Restart heights 0.3-0.6 m over 4 runs; the lower bound moved from 0.25 m to
  the 0.15 m floor after a 0.3 m run, and a 2 m upper bound added (Codex).
- 10 of 10 at the new head: OpticalFlowFocusHeight, FlowHeightMinTerrainPath,
  FlowFocusHoldAfterLanding, OpticalFlow, OpticalFlowLocation,
  OpticalFlowLimits, OpticalFlowCalibration, EK3_RNG_USE_HGT,
  LoiterNoCompassYaw, Replay.

## 2026-09-22: the log12 A/B re-derived, and windowed properly

Replayed log12 twice through the same tree, the only difference being `minHeight`
cut to `rngOnGnd + 0.05` so flow fuses below the floor. Core 1 is the flow lane
(`EK3_SRC_OPTIONS` bit 3, `EK3_SRC2_VELXY` 5). Velocity error against GPS:

| airborne segment | floor at 2.0 m | floor cut to ground clearance |
|---|---|---|
| below 2.0 m, where the change acts (n=171) | **2.071 m/s** | **0.628 m/s** |
| above 2.0 m, control (n=272) | 1.093 m/s | 1.120 m/s |
| on the ground (n=2498) | 0.040 m/s | 0.041 m/s |

The control leg is the point: above the floor the arms are within 2.5%, so the
below-floor gap is the change and nothing else. Cost is concentrated on the final
approach, 4.3 m/s against under 1 m/s.

**The ground dwell has to be excluded.** log12 sat armed for 487 s before flying,
and an unwindowed split gives 0.526 against 0.164 over 2669 samples that are
almost all stationary - a number about ground time dressed up as a number about
landing. The airborne window is 501.4 to 590.2 s from the flight's own
NOT_LANDED and LAND_COMPLETE events.

This supersedes the earlier climb/descent figures (1.60 -> 1.01 and 2.25 -> 1.67):
same direction, but those windows were not reconstructable and the below/above
floor split is tied to the mechanism instead of to hand-picked spans.

`plots/flow_hgt_min_log12.png`, regenerated by `plots/make_plots_log12.py`.

## Round of 2026-09-22: the sustain had no height term (2026-09-22)

AP-Review re-reviewed at `54cd8177fa`, confirmed every previous finding fixed
(the build blocker by rebuilding both heads), and found a new BUG in the same
area this round's readiness gate touches.

Past the carried height's 5 s the hold was sustained by `rngOutOfRangeLow`
alone. That is also what a dead sensor reports, so a range finder stuck below
its minimum held the flow off at any altitude - and with flow held off counting
as not ready to use, relative aiding never came back for the rest of the armed
flight. The gate this round added turned a 5 s churn into a permanent loss.

Fixed by requiring the carried height as well, with half a metre of cushion so
noise at the floor cannot end a hold that is working:

    flowFocusBelow = (flowFocusBelow && rngOutOfRangeLow && (aglEst < minHeight + 0.5f)) ||
                     (aglEstValid && (aglEst < minHeight));

`FlowFocusHoldReleasesWithDeadRangeFinder` is the A/B (tier 2, SITL): land on
flow so the hold engages on a range that really is below the floor, set
RNGFND1_MIN 50 so the sensor can never report anything else, wait out the carry
window, climb. Without the fix the climb to 5 m never gets "started relative
aiding"; with it aiding is back at 5.2 m. FlowFocusHoldAfterLanding still
restarts at 0.4 m, and OpticalFlowFocusHeight, FlowHeightMinTerrainPath,
OpticalFlow, OpticalFlowLimits, OpticalFlowCalibration, EK3_RNG_USE_HGT,
LoiterNoCompassYaw and Replay pass at the new head.

Two of the round's notes went in with it: `resetHeightDatum()` moves
`flowFocusRngPosD` (the last position.z discontinuity that did not), and the
GNDCLR description now says a too-high value costs aiding rather than samples.

## Round of 2026-09-29: rebase, the AGL KF check, and the review threads

Head `2f411ad1c4` -> `2714d632d1`, rebased onto master (it was 215 commits
behind), 20 commits. Four threads answered on 2026-09-29, plus the
2026-09-23 dev-call action: check Rishabh's AGL KF (`EK3_OPTIONS` bit 3,
`UpdateAglKf`, master `306d55abad`) for the height, and split out the SITL
changes.

### Code changes folded in

- peterbarker's `#endif  // EK3_FEATURE_RANGEFINDER_MEASUREMENTS`
  suggestion, applied; thread resolved.
- A comment on the floor `rngOnGnd + 0.05` (peterbarker, "comment why this
  is the right value"): 5 cm is clear of the jitter of a range finder
  resting on the ground and below any hover height; the sensor's own limit
  is FLOW_HGT_MIN.
- `= 0` defaults on `minHeight` so every commit compiles; see "Superseded
  2026-09-29" under round 3. The four intermediate commits that did not
  build alone were a pre-existing split problem, not new.
- Measured: all 20 commits build; plane builds; copter builds with
  `AP_RANGEFINDER_ENABLED 0`.
  Superseded 2026-10-11: copter and plane only; Replay failed at two
  commits. See "Superseded 2026-10-11" under round 3.

The gate itself is unchanged in logic. Re-read at `2714d632d1`
(`AP_NavEKF3_OptFlowFusion.cpp`, `SelectFlowFusion`): fresh range under
500 ms, compare the carried height with the floor; stale, the carried
height counts for 5 s, and past that a hold continues only while the
sensor reports out of range low and the carried height is within 0.5 m of
the floor. That matches the round of 2026-09-22 above. The check still
runs before `EstimateTerrainOffset()`.

### Review threads answered

| thread | answer |
|---|---|
| rishabsingh3003: avoid `stateStruct.position.z` when flying low? | While the range is fresh the check uses the range and never position.z. position.z only carries the last range across a dropout, for at most 5 s |
| peterbarker: comment why `rngOnGnd + 0.05` is the right value | comment added, above |
| peterbarker: how does this work with the terrain height estimator? | The check runs before `EstimateTerrainOffset()`, so a withheld sample is withheld from the terrain estimator too; `FlowHeightMinTerrainPath` covers it. Range rather than terrainState because on the `EK3_FLOW_USE` terrain path terrainState is fused from the same flow |
| peterbarker: `#endif` comment | applied, resolved |
| dev call 2026-09-23: use the AGL KF | measured and rejected, below |
| dev call 2026-09-23: split out the SITL changes | #34533, see "Relationship to #33484" |

### FlowFocusHoldAfterLanding rewritten (tier 2)

The test now flies twice, `SIM_BARO_GEFF_M` 0 and 1.5, and checks the
restart height against true height (`SIM_STATE.alt` minus its on-ground
value) instead of `GLOBAL_POSITION_INT.relative_alt`. This is a different
measurement from the 2026-09-18 restart heights (0.3-0.6 m over 4 runs) and
the 2026-09-22 0.4 m, which were EKF relative altitude; those stand as
taken.

| run, at `2714d632d1` | restart, true height | floor |
|---|---|---|
| no ground effect | 0.35 m | 0.15 m |
| `SIM_BARO_GEFF_M` 1.5 | 0.41 m | 0.15 m |

On the ground the hold held: no restart through the 12 s dwell.

Before the rewrite, under ground effect the old assertion failed ("Relative
aiding restarted below the focus floor (-0.5 m)", and -0.9 m on another
run). A test artefact, not a gate fault: the log showed the restart at
0.24 m true with the range reading 0.19 m (status Good), while the EKF
height read -1.42 m. The baro ground effect pulls the EKF height down, so
relative_alt was the wrong observable.

### Measured and rejected (2026-09-29)

| change | argument for | measured | why rejected |
|---|---|---|---|
| the AGL KF height for the floor check when `EK3_OPTIONS` bit 3 is set (dev call 2026-09-23) | under bit 3 the flow is already scaled by `MAX(aglKfH, rngOnGnd)` (`heightAboveGndEst` in OptFlowFusion), and the AGL KF runs on its own vertical velocity, not position.z (Rishabh's concern) | at `2f411ad1c4` plus the change, SITL, "Landing below the range finder minimum" subtest of `OpticalFlowFocusHeight` with `EK3_OPTIONS` 8: flow innovation updates from range low to disarm 123 over 12.4 s (FAILED, "flow fused below FLOW_HGT_MIN after the range finder went out of range low"); 160 over 16.6 s with `SIM_BARO_GEFF_M` 1.5; the range gate (the PR) 0 | after the range drops out low the AGL KF stays `aglKfValid` for 5 s on IMU prediction alone and drifts above the floor, releasing the hold, which then never re-engages |
| the AGL KF only while the range is fresh (under 500 ms) | keeps the AGL KF's filtering where it has a measurement, falls back to the range gate otherwise | same subtest and build: 5 updates leaked (FAILED), in both runs (no ground effect, `SIM_BARO_GEFF_M` 1.5) | still leaks at the dropout; the gate stays on the range |

The mechanism in the first row is from the log, one run per arm; the
counts are the measurement.

### Tests at `2714d632d1` (tier 2)

OpticalFlowFocusHeight, FlowHeightMinTerrainPath, FlowFocusHoldAfterLanding,
FlowFocusHoldReleasesWithDeadRangeFinder and OpticalFlow pass.

### Open

- #34533 has to merge first, or #34292 and #33484 drop the SIM_FLOW_OFS
  pair when they rebase.
- The Replay of log65/66/67 and the flight items under round 3's "Open"
  are unchanged by this round.

## Round of 2026-09-30 (AP-Review at 2714d632d1): the post-landing failsafe, fixed 2026-10-03

On fix/34292 (local, not pushed). The bot's blocker reproduced: after a
LOITER landing with an origin and the default DISARM_DELAY, the hold discards
every flow sample at the ground clearance, relative aiding times out and the
armed vehicle failsafes to LAND. The fix fuses zero flow below the floor once
the vehicle is landed.

What "landed" means took three tries, and the first two were wrong:

- Height alone (4595d2f234): within 5 cm of GNDCLR on a fresh range, or within
  0.55 m while the range finder reports out of range low. Four reviewers found
  the second band fuses "not moving" in a hover below RNGFND_MIN. SITL, 0.37 m
  hover after a touchdown with RNGFND1_MIN 0.6 and FLOW_HGT_MIN 1.0: 13-17
  innovation updates and aiding never stopped, 3/3 runs.
- `dal.get_time_flying_ms() == 0` on every vehicle: rejected by inspection.
  Plane's is_flying (is_flying.cpp update_is_flying_5Hz) with no GPS fix ever
  and no airspeed sensor reduces to airspeed_EAS && !is_still, so it can read
  false in flight; a landing roll-out is below the floor and moving. Copter's
  own flag is suspect too, see the tester C's F3 note (no NOT_LANDED logged through
  a flight) and 32972 (land_complete forced true by a mid-air disarm).
- Kept: COPTER vehicle class && time_flying_ms == 0. Plane, QuadPlane and
  Rover keep the discard.

### Superseded 2026-10-03 by the range finder's on_ground()

The COPTER class gate was withdrawn: the EKF must carry no vehicle-specific
code, and Copter's own flag stays landed through a slow takeoff, THROW and a
re-arm after a mid-air disarm. Kept instead: `on_ground()` (an interim
`!get_fly_forward() &&` was dropped: Rover sets it false at low throttle and
Sub always, so it is no motion test; moving on the ground is a stated limit), a new AP_RangeFinder accessor (Good within 0.05 m of GNDCLR, or
OutOfRangeLow), recomputed in the DAL from logged RRNI/RRNH so Replay agrees.
OutOfRangeLow counts as the ground by maintainer decision; where RNGFND_MIN >
GNDCLR + 0.05 a hover below the minimum fuses zero (MIN description says so).
SFD airframes read 0.00 OutOfRangeLow on the ground (MIN 0.05, GNDCLR 0), so
this reaches them; a Good-only rule changed only log66.

onGroundNotMoving was considered and rejected by measurement (tier 1, IMU at
25 Hz from the logs, the movement check's own ratios): armed on the ground
after landing gyro_diff 15.5-21.6x and accel_diff 2.0-3.4x threshold (log281
t=213, log66 t=63); steadiest hover gyro_diff 3.6-3.8x (log19, 2.4 m);
disarmed 0.16-0.73x. It reads "moving" whenever the motors spin.

Replay (tier 1b), 14 logs, beta stack: 12 change, every one from the ground
(before liftoff or after touchdown). Ground wander log281 after landing 2.2 m
-> 0.02 m (flown cores 0.01), log19 flow lane 0.63 -> 0.09 m; pre-liftoff
unchanged. Airborne flow-lane velocity against the GPS lane unchanged to
0.015 m/s rms on every log. pymavlink's Cython fast indexer misreads a float
in the log280 replay output as a message header ("Invalid length in FMT");
PYMAVLINK_FAST_INDEX=0 reads it.

SITL (tier 2): the low-hover leg (FLOW_HGT_MIN 1.0, hover 0.42 m, range Good)
discards (0 fusions) and fails on a mutant that ignores the reading's height;
OpticalFlowFocusHeight landing with RNGFND1_MIN 0.2 and 0 both fuse zero,
drift 0.03-0.04 m, measured-flow mutant 2.44 m; dead range finder keeps
aiding through the climb.

Evidence for the kept version (SITL, tier 2): the low-hover leg passes 5/5
with 0 updates and aiding stopping on the timeout (samples discarded); the
LOITER landing has no failsafe; OpticalFlowFocusHeight with a 2 rad/s flow
offset after touchdown drifts 0.02-0.03 m against 2.44 m for a mutant fusing
measured flow at rest.

Replay (tier 1b) of the 14 cached SFD logs through the land-detector version
on the beta stack: divergence only between touchdown and disarm, or before
liftoff, never in flight. Ground wander before disarm on log281 replayed cores
2.2 m without the fix, 0.05 m with it, against 0.01 m on the flown cores;
log19 flow lane 0.63 m to 0.07 m.

Open: a copter whose land detector reads landed in flight (mid-air disarm and
re-arm, the tester C's F3 case) and is below the floor would fuse zero. Sensors that
report quality 0 at the ground store no sample, so get no benefit (safe).

Superseded 2026-11-11, for the F3 case here and in "What 'landed' means"
above: it is unconfirmed. It rests on a missing NOT_LANDED event, the
log is no longer on the analysis machine, and `../32972/` reads the same
flight's takeoff window, which closed 3.0 s after arm, as `land_complete`
clearing at arm. A scan of nine other logs from the same tester (44 arms)
found NOT_LANDED on every arm that flew (`../35105/`). The mid-air
disarm and re-arm case and THROW's wait still stand.

Pushed 2026-10-03: 34be757539 -> e36aab7b08 (fast-forward; RangeFinder and DAL before the EKF commit; every commit builds).
Reply posted 2026-10-03: https://github.com/ArduPilot/ardupilot/pull/34292#issuecomment-5973856808

Superseded 2026-10-11 by a SITL run: "(safe)" in the Open paragraph held
only for the first flight after boot. The rest reading added on
2026-10-04 (fce18e43fe) was cleared only at EKF init, so a sensor that
stores no sample on the ground before a later flight left the previous
flight's reading in place, and a hover within 5 cm of it fused zero flow:
40 and 45 zero-flow fusions in a 0.44-0.47 m hover under a 1 m floor at
the 5240bea63a code, 0 with the reading cleared on disarm (round of
2026-10-11). The 2026-10-05 reply 5991533245 rests on the same claim. And
"every commit builds" in the push line was copter only: Replay failed at
e1cad3f6a5 and 438e9b46d6.

## 2026-10-08: squashed after flight test

Head 4566254c91 -> d3b59dec34, 33 -> 17 commits on the same base, content identical
(empty diff against the pre-squash head); every commit builds on its own. Follow-ups folded into their
commits. The four drop-the-default commits stay separate: each can only land after every caller further
up the DAL -> EKF -> AHRS -> OpticalFlow chain passes the argument, and folding them earlier breaks the build.

Superseded 2026-10-11: "every commit builds on its own" was copter only.
Replay failed at 339643ebf2 and b8811e996b (cb90789621 and c6b3a151bc after
the rebase), because the `handle_message(ROFH)` hunk stayed in the ROFM
commit; the 2026-10-04 reply had promised that move for this squash.

- 715bc01889 SITL: add SIM_FLOW_OFS optical flow rate offset for fault injection
- 29700f3ff8 AP_OpticalFlow: apply SIM_FLOW_OFS offset to the SITL flow rate
- 3e7b00ee35 AP_RangeFinder: add on_ground() for a reading taken on the ground
- 06103188b1 AP_DAL: force out an IFCHANGED block dropped before logging starts
- 339643ebf2 AP_DAL: carry the flow minimum focus height in a new ROFM message
- b8811e996b AP_NavEKF2: pass the optical flow minimum focus height to the DAL
- 5bbd6ce8c2 AP_NavEKF3: discard optical flow below the sensor's focus height
- 9d37beefbc AP_AHRS: forward the optical flow minimum focus height
- 4f5125d6b2 AP_OpticalFlow: add FLOW_HGT_MIN, the sensor's minimum focus height
- f4cfeb2267 AP_DAL: drop the default for the flow minimum focus height
- 687d61eee7 AP_NavEKF2: drop the default for the flow minimum focus height
- 8150d701fb AP_NavEKF3: drop the default for the flow minimum focus height
- f436b5b191 AP_AHRS: drop the default for the flow minimum focus height
- 86024f8e7a AP_DAL: give the range finder backend on_ground()
- e6fc7d245f AP_NavEKF3: fuse zero flow on the ground below the focus floor
- e94b68d217 Replay: handle the ROFM optical flow metadata message
- d3b59dec34 autotest: cover the optical flow focus height floor

## 2026-10-04 to 2026-10-08: the rest reading, the flight, the rebase

Added 2026-10-11; the record had stopped at the 2026-10-08 squash.

- 2026-10-04, AP-Review at e36aab7b08 (comment 5979260726): the landing
  failsafe still fired when the landed range read more than 5 cm above
  RNGFNDx_GNDCLR (its SITL: SIM_SONAR_OFFSET 0.2, landed 0.19 m, GNDCLR
  0.10, FLOW_HGT_MIN 0.3, LOITER, DISARM_DELAY 10). Fixed by amending
  fce18e43fe: the rest test also accepts a range within 5 cm of the one
  read on the ground before takeoff (`flowFocusRestRng`, learned while
  disarmed from each stored flow sample, kept only under the floor). SITL:
  that 0.19 m LOITER landing ends in "EKF variance" at e36aab7b08 and
  disarms in LOITER with the reading. Replay of 12 flow logs unchanged.
  20c92dbfc4 writes ROFM again in a log that starts after the first. Reply
  5979802458 promised the Replay-per-commit move "in the final squash"; it
  was not made there (see 2026-10-11).
- 2026-10-04, AP-Review at 20c92dbfc4 (5983530344): nothing blocking. A
  landing that reads more than 5 cm further than the takeoff still
  failsafes; the reference is missed when the sensor reports quality 0
  before arming or FLOW_HGT_MIN is set after arming.
- 2026-10-05 09:14, reply 5991533245: same-level ground is the stated
  assumption, now in the FLOW_HGT_MIN description (4566254c91); with no
  reading learned the test falls back to on_ground() against GNDCLR. Wrong
  after the first flight after boot: see the superseded note under the
  round of 2026-09-30, and the round of 2026-10-11.
- 2026-10-05, AP-Review at 4566254c91 (5994333673): raised the carry-over
  (`flowFocusRestRng` cleared only at EKF init, so a later flight with no
  flow sample on the ground uses the previous flight's reading) and the
  wording at AP_OpticalFlow.cpp:110. Neither was answered that day.
- 2026-10-05, flight test (tier 1), reply 5998718622: FLOW_HGT_MIN 0.15,
  flow lane primary. In a 12-17 s hover at 0.12-0.18 m the flow
  innovations stopped updating below the floor; relative aiding was kept
  through the low hover and 8 s armed on the ground; both takeoffs and
  landings were clean, no failsafe. The range finder read out of range low
  on the ground, so on_ground() held the rest and the learned reading was
  not exercised. Flow-lane velocity error below 0.15 m was 0.06-0.09 m/s
  with the floor and the same without, so the floor's benefit was not
  measured on this airframe. Replay reproduced the flight exactly. The log
  is not named in this repo (owed, with a REPLAY_LOGS.md row).
- 2026-10-08: after the squash above (d3b59dec34), rebased onto 1f1251a67e
  as 5240bea63a. `git range-diff` (2026-10-11): 16 of 17 commits
  identical, 89b643d0d9 differing only in a context line (`_options` is
  AP_UInt16 on the new base). AP-Review of 5240bea63a: comment 6066298755.

## 2026-10-11: AP-Review round at 5240bea63a, fixes

On local `fix/pr-flow-hgt-min` (not pushed), from `andyp1per/pr-flow-hgt-min`
5240bea63a. Findings from comment 6066298755.

### H1, the rest reading carried over between flights: RESOLVED

d644bd73ce (fixup! 13a42b2c36) clears `flowFocusRestRng` on the disarm edge
in `controlFilterModes()`, beside `timeAtArming_ms`. `motorsArmed` comes from
`dal.get_armed()`, so it replays, and nothing in it is vehicle-specific. A
flight now uses only a reading taken after the last disarm. The core.h
comment says so (same fixup).

Test: a two-flight leg at the end of FlowFocusHoldAfterLanding (04eebe9097),
no reboot between flights. FLOW_HGT_MIN 1.0 and SIM_SONAR_OFFSET 0.8, so the
ground reads 0.79 m and is learned; ALT_HOLD flight to 2 m and land;
SIM_FLOW_OFS_X 5 from touchdown until the second flight is armed; disarm;
SIM_SONAR_OFFSET 0 (ground reads 0.00 m); arm; offset off; hover. The 5 rad/s
rate is over the EKF's 4.2 rad/s corrupt-data limit, so `writeOptFlowMeas()`
still runs (takeOffDetected resets on the ground) but no sample is stored,
as with quality 0. SIM_FLOW_ENABLE 0, the first idea, stops the callbacks
altogether and leaves takeOffDetected stale from the last flight, which a
quality-0 sensor does not. The leg checks that no flow was fused between the
flights (XKF5 flow innovations unchanged), that the hover range is within
0.05 of the first ground reading, then 0 fusions in the hover and "EKF3 IMU0
stopped aiding".

| build (tier 2, SITL) | hover | hover range max | fusions between flights | fusions in hover | stopped aiding | result |
|---|---|---|---|---|---|---|
| fix, probe copy of the leg | 0.41 m | 0.51 m | 0 | 0 | yes | pass |
| fix, full test at the tip | 0.42 m | 0.52 m | 0 | 0 | yes | pass |
| clear reverted, probe copy | 0.47 m | 0.55 m | 0 | 45 | no | fail, intended assertion |
| clear reverted, full test | 0.44 m | 0.53 m | 0 | 40 | no | fail, intended assertion |

Every other leg of FlowFocusHoldAfterLanding passed in the reverted run.

Not covered (derived from the source, not measured, not raised by the bot):
the reading is the last stored sample while disarmed on the ground, so a
sensor that stops storing samples as it is set down, for instance lowered
by hand through its focus limit, keeps a reading from wherever its last
sample was taken, if that was under the floor. The disarm clear does not
reach that within one flight. Replay: the clear can change a replay only
where no flow sample is stored between a disarm and the next takeoff
(derived from the source); the 14-log Replay is not re-run at this code
(owed).

2026-10-12: that gap is closed by the one-second clear of the round of
2026-10-12, which the bot raised as the same mechanism before the first
flight.

### H2, Replay did not build at two commits: RESOLVED, needs a move in the squash

7c406392dd (fixup! cb90789621) takes the `handle_message(ROFH)` hunk out of
the ROFM commit and 709a4f499d re-adds it as its own commit, "AP_DAL: pass
the logged flow focus height to the estimators in Replay", which must sit
directly after 0e57f0384e (both estimators then take `minHeight`) and before
340e4a8254 / 2128795a35 (the EKF2 default goes at 67e0ab68c4, so it cannot
go later).

Verified without a rebase on `tmp/34292-reordered`, built from 1f1251a67e by
cherry-picking in the final order with the fixups and amend! messages
applied: its tree equals the fix branch tip's (7abce4841d both).
Built 2026-10-11 at every one of its 18 commits: `./waf copter` and
`./waf --targets tool/Replay` both succeed at all 18, including the ROFM and
EKF2 commits that failed before (2026-10-10 at 5240bea63a: Replay failed at
cb90789621 and c6b3a151bc only).

Todo order for the squash (`git rebase -i --autosquash 1f1251a67e` on
`fix/pr-flow-hgt-min`, then move one line):

```
pick 367ac1bd68 SITL: add SIM_FLOW_OFS ...
pick 629245031e AP_OpticalFlow: apply SIM_FLOW_OFS ...
pick eeb9ab632f AP_RangeFinder: add on_ground() ...
fixup -C fb91e97c80 amend! AP_RangeFinder: add on_ground() ...
pick c6f58774cb AP_DAL: force out an IFCHANGED block ...
pick cb90789621 AP_DAL: carry the flow minimum focus height in a new ROFM message
fixup 7c406392dd fixup! AP_DAL: carry ...
fixup -C f224417f9a amend! AP_DAL: carry ...
pick c6b3a151bc AP_NavEKF2: pass the optical flow minimum focus height to the DAL
pick 0e57f0384e AP_NavEKF3: discard optical flow below the sensor's focus height
fixup -C 53b3ff785a amend! AP_NavEKF3: discard ...
pick 709a4f499d AP_DAL: pass the logged flow focus height to the estimators in Replay   <- moved here
pick 340e4a8254 AP_AHRS: forward the optical flow minimum focus height
pick 89b643d0d9 AP_OpticalFlow: add FLOW_HGT_MIN ...
fixup ea0e473533 fixup! AP_OpticalFlow: add FLOW_HGT_MIN ...
fixup -C bb84b728dd amend! AP_OpticalFlow: add FLOW_HGT_MIN ...
pick 2128795a35 AP_DAL: drop the default ...
pick 67e0ab68c4 AP_NavEKF2: drop the default ...
pick bdde7d8f18 AP_NavEKF3: drop the default ...
pick e4616b3914 AP_AHRS: drop the default ...
pick 833ed8ba6b AP_DAL: give the range finder backend on_ground()
pick 13a42b2c36 AP_NavEKF3: fuse zero flow on the ground below the focus floor
fixup d644bd73ce fixup! AP_NavEKF3: fuse zero flow ...
fixup -C a19a06d706 amend! AP_NavEKF3: fuse zero flow ...
pick 777d06c625 Replay: handle the ROFM optical flow metadata message
pick 5240bea63a autotest: cover the optical flow focus height floor
fixup 04eebe9097 fixup! autotest: cover ...
fixup -C 3d7b69ce0f amend! autotest: cover ...
```

After the squash the tree should be 7abce4841d, the same as
`tmp/34292-reordered`, whose 18 commit messages are the ones intended.

### H3, cb90789621's stale reason for ROFM: RESOLVED (message)

f224417f9a (amend!) replaces the misparse argument with the current one,
measured above under "How the value reaches the EKF": an appended float
fails SITL's structure check at boot (44 != 47), and one inserted before the
quality makes old logs replay with quality 0 (derived). The EKF3 playbook's
"Never grow an existing DAL struct" paragraph has the same stale reasoning;
it is for the main session to update.

### H4, the FLOW_HGT_MIN wording: RESOLVED

ea0e473533 (fixup! 89b643d0d9): "assumes the rangefinder reads no more than
0.05 further at landing than before that flight's takeoff", replacing
"lands on ground level with where it took off".

### H5, the bot's other notes: DEFERRED

A landing that reads more than 0.05 further than before takeoff still
discards the flow (maintainer call; the description now states the exact
assumption). Two downward range finders: the DAL on_ground() uses the
orientation-wide clearance and the reading has no sensor index (rare,
acknowledged 2026-10-04). `rofm_resend` is not serialised with the flow
write path (no change asked, matches base's ROFH writes).

### Commit messages

amend! commits rewrite every squash-concatenated message so each describes
the final change: eeb9ab632f (fb91e97c80), cb90789621 (f224417f9a),
0e57f0384e (53b3ff785a; also restores the sentence the 10-08 squash lost,
"#34380 proposes) and no user settings, 5 runs each: without it none of",
from d0c1f6a5e0), 89b643d0d9 (bb84b728dd), 13a42b2c36 (a19a06d706; it
never described the rest reading the 10-04 amend added) and 5240bea63a
(3d7b69ce0f). 367ac1bd68 and 629245031e are left: they are shared verbatim
with #33484 (25b2b7c2b4, f7d496a483), whose single-axis lockout their
first message names.

### Tests at the fix tip (tier 2)

All four pass, binary built at the fix branch tip: OpticalFlowFocusHeight
(landings: 59 and 61 flow fusions after the bad flow, drift 0.03 and
0.02 m; old range: 83 updates in 8.4 s), FlowHeightMinTerrainPath (AFI low
leg max 0, high leg 62), FlowFocusHoldAfterLanding (low hover 0 fusions in
66 XKF5 at 0.41 m; LOITER landings at 0.00 m and 0.19 m ground range; the
new leg as in the table), FlowFocusHoldReleasesWithDeadRangeFinder.

### Reply draft (not posted)

Thanks. The carry-over your 2026-10-05 review raised was real, and the reply that day missed it: the rest reading was only cleared at EKF init, so after the first flight a sensor that stored no flow sample on the ground kept the previous flight's reading. It is now cleared on disarm, and FlowFocusHoldAfterLanding has a two-flight leg without a reboot: with the reading kept, a 0.44-0.47 m hover under a 1 m floor fused zero flow 40-45 times; cleared, the flow is discarded (0) and aiding stops.

- Replay at every commit: the handle_message(ROFH) change is now its own AP_DAL commit after the EKF3 one, and copter and Replay build at every commit.
- cb90789621's message now gives the current reason for ROFM: log_ROFH ends in a uint8_t, so an appended float brings padding and SITL rejects the structure at boot (44 != 47), while inserting it before the quality makes older logs replay with quality 0.
- The FLOW_HGT_MIN text now says it assumes the rangefinder reads no more than 0.05 further at landing than before that flight's takeoff.

Pushed 2026-10-11: `pr-flow-hgt-min` `5240bea63a` -> `f9cae55929` (force, autosquashed), 18 commits, the ROFH handler moved into its own AP_DAL commit after the EKF3 one; every commit's tree identical to the reordered branch that built copter and Replay at each commit. Mechanical gate (/pr-review checks, with the new squashed-subject scan) clean. PR replies drafted, not posted.

Reply to the AP-Review round posted 2026-10-11 (issue comment 6110170098), the text drafted above.

## 2026-10-12: AP-Review round at f9cae55929, fixes

On local `fix2/pr-flow-hgt-min` (not pushed), from
`andyp1per/pr-flow-hgt-min` f9cae55929. Findings from the AP-Review of that
head (Verdict: COMMENT, nothing blocking). It confirmed last round's fixes:
the two-flight leg passed 5 of 5 SITL runs with 0 hover fusions and
failed with 43 when the disarm clear was removed; copter and Replay build
at all 18 commits; the ROFH padding argument in 121a9b686b's message is
right.

### R1, a rest reading learned before the first arming goes stale: RESOLVED

The bot's probe at f9cae55929 (its SITL, tier 2): 0.79 m learned after
boot, flow samples stopped, ground then reading 0.00 m, a 0.38 m hover
under a 1.0 m floor fused zero flow 33 times with aiding kept (25 on a
second run). The disarm clear does not fire before a first flight, and the
reading is only refreshed from a stored sample.

8cda174a54 (fixup! b5cd1c907f): in `SelectFlowFusion()`, beside the
refresh, the reading is cleared while on the ground (`onGround`, which is
`!motorsArmed` on every vehicle class) once
`imuSampleTime_ms - flowValidMeaTime_ms > 1000`. The disarm-edge clear in
`controlFilterModes()` stays. Both inputs are EKF core state built from
DAL data, so it replays; nothing in it is vehicle-specific. It only ever
removes a reading, so it cannot make zero flow fuse where it did not.

Which timestamp, from the source (derived, not measured):
`flowMeaTime_ms` is set on every `writeOptFlowMeas()` call that passes the
rate limit, before the quality and 4.2 rad/s test, so it is not the time
of a stored sample. `flowValidMeaTime_ms` is set beside `storedOF.push()`,
and also to now on entry to AID_RELATIVE (`setAidingMode()`); with quality-0
samples still arriving the EKF re-enters relative aiding every 5 s, so the
clear can be put off by up to a second after such an entry. Nothing
relearns the reading without a stored sample, so that only delays it.
`flowDataValid` cannot be used: the pre-takeoff path forces it true.

This also closes last round's "Not covered" note (a sensor that stops
storing samples as it is set down kept a reading from its last sample).

Test (672ebdfe57, fixup! f9cae55929): the two-flight leg at the end of
FlowFocusHoldAfterLanding is now a loop of two variants. The new one
reproduces the probe with no first flight: SIM_SONAR_OFFSET 0.8 and
FLOW_HGT_MIN 1.0, reboot, ready to arm (ground reads 0.79 m, learned),
ALT_HOLD, SIM_FLOW_OFS_X 5 (over the 4.2 rad/s limit, the quality-0
stand-in) until "stopped aiding", SIM_SONAR_OFFSET 0 (ground 0.00 m), arm,
offset off, hover. Same checks as the two-flight variant: no flow fused
while no sample is stored, hover range within 0.05 of the learned reading,
then 0 fusions in the hover and "EKF3 IMU0 stopped aiding".

| build (tier 2, SITL, 2026-10-12) | variant | hover | hover range max | fusions, no sample stored | fusions in hover | result |
|---|---|---|---|---|---|---|
| fix, leg run | two flights | 0.42 m | 0.52 m | 0 | 0 | pass |
| fix, leg run | after boot | 0.42 m | 0.51 m | 0 | 0 | pass |
| fix, all-four run | two flights | 0.44 m | 0.53 m | 0 | 0 | pass |
| fix, all-four run | after boot | 0.43 m | 0.52 m | 0 | 0 | pass |
| one-second clear reverted, run 1 | two flights | 0.43 m | 0.52 m | 0 | 0 | pass |
| one-second clear reverted, run 1 | after boot | 0.44 m | 0.52 m | 0 | 42 | fail, intended assertion |
| one-second clear reverted, run 2 | two flights | 0.44 m | 0.53 m | 0 | 0 | pass |
| one-second clear reverted, run 2 | after boot | 0.42 m | 0.51 m | 0 | 39 | fail, intended assertion |
| disarm clear removed, one-second clear kept | two flights | 0.41 m | 0.51 m | 0 | 0 | pass |
| disarm clear removed, one-second clear kept | after boot | 0.44 m | 0.52 m | 0 | 0 | pass |

Every other leg of FlowFocusHoldAfterLanding passed in every run above.

The last two rows mean the two-flight variant no longer isolates the
disarm-edge clear: with samples stopped for 5 s while disarmed, the
one-second clear covers it too (1 run). The edge clear is kept for what
the one-second clear cannot reach (derived from the source, not measured):
a sensor that stops reporting altogether, so `writeOptFlowMeas()` is not
called, leaves `takeOffDetected` latched from the flight (only
`detectOptFlowTakeoff()` resets it, and only from that call), so the
`!takeOffDetected` branch holding the new clear is not reached after the
landing; and a re-arm within a second of disarm. No test covers either; a
SIM_FLOW_ENABLE 0 variant would reach the first.

Replay: the 14-log Replay is still not re-run at this code (owed). The
one-second clear can change a replay only where a reading under the floor
was learned and the sensor then stored nothing for a second while disarmed
(derived from the source).

### R2, the bot's unchanged notes: DEFERRED

As last round (H5): a landing reading more than 0.05 above both
RNGFNDx_GNDCLR and the reading before takeoff still discards flow below
the floor (documented, maintainer call); two downward range finders share
the orientation-wide clearance and the reading has no sensor index;
`rofm_resend` is not serialised with the flow write path, as with base's
ROFH writes. No change asked.

### Commit messages

48ba55b983 (amend! b5cd1c907f) rewrites the rest-reading paragraph to
describe both clears, with the numbers above and last round's 40 and 45
(neither clear, two flights). 20a524ca76 (amend! f9cae55929) describes the
leg's two variants. Every other paragraph is unchanged.

### Builds and tests (2026-10-12)

`./waf copter` and `./waf --targets tool/Replay` succeed at the fix tip
20a524ca76 and on scratch branch `tmp/34292-fix2-ekf` (b5cd1c907f with
8cda174a54 cherry-picked as a189ddfc5c), the commit the fixup lands in.
The two commits after it (749bcd09c0 Replay, f9cae55929 autotest) carry no
EKF change, so with the fixup their C++ trees equal the tip's. flake8 on
arducopter.py clean; astyle leaves the new lines alone; `git diff --check`
clean.

All four flow focus tests pass at the tip binary, one run:
OpticalFlowFocusHeight (landings: 46 and 53 flow fusions after the bad
flow, drift 0.01 and 0.03 m; old range: 83 updates in 8.4 s),
FlowHeightMinTerrainPath (AFI low leg max 0, high leg 62),
FlowFocusHoldAfterLanding (low hover 0 fusions in 66 XKF5 at 0.45 m;
LOITER landings at 0.00 m and 0.19 m ground range; the stale-reading legs
as in the table), FlowFocusHoldReleasesWithDeadRangeFinder.

Squash: an autosquash onto 1f1251a67e places 8cda174a54 and 48ba55b983
after b5cd1c907f, and 672ebdfe57 and 20a524ca76 after f9cae55929; no line
needs moving and no conflict is expected (the EKF fixup cherry-picked
cleanly onto b5cd1c907f).

### Reply draft (not posted)

Thanks, confirmed and fixed: while disarmed the rest reading is now also cleared once no flow sample has been stored for a second, alongside the disarm clear. FlowFocusHoldAfterLanding has your probe as a second variant of the stale-reading leg (0.79 m learned after boot, samples stopped, ground then 0 m, a 0.42-0.44 m hover under a 1 m floor): 42 and 39 zero-flow fusions without the new clear, 0 with it and aiding stopped.

### Note 2026-10-13: unflown fixes squashed into flown commits

The 2026-10-11 push (`f9cae55929`) autosquashed review fixes that change behaviour into commits that had flown: the zero-flow-at-rest commit now also carries the disarm-edge clear of the rest reading (the FLOW_HGT_MIN text and the Replay commit move do not change behaviour). That breaks the rule now in the root playbook (never squash an unflown behaviour change into a flown commit), so the flight evidence recorded above for those commits covers the code before that push, not this part of it. Not rewritten again, to spare reviewers the churn; the beta carries the change as its own commit (topup15 `11d7e1336f`), and flight results on it will be recorded against that commit. From 2026-10-12 review fixes that change behaviour go on top as new commits.

Pushed 2026-10-13: `f9cae55929` -> `9e086e9d5d` (fast-forward): `16506a6866` (one-second rest-reading clear), `9e086e9d5d` (its test). Nothing squashed. Mechanical gate clean. Replies not posted yet.

Reply to the second AP-Review round posted 2026-10-13 (issue comment 6134597795).

## 2026-10-14: AP-Review round at 9e086e9d5d, fixes

On local `fix4/pr-flow-hgt-min` (not pushed), from
`andyp1per/pr-flow-hgt-min` 9e086e9d5d. Findings from the AP-Review of
that head (Verdict: COMMENT, nothing blocking). It confirmed last round's
fix: with the one-second clear FlowFocusHoldAfterLanding passed 3 of 3
with 0 fusions in both stale-reading hovers; without it the after-boot leg
failed 2 of 2 with 37 and 44 fusions. Every run below was made on
2026-10-13 by the host clock; the heading follows the round's name.

### A1, the low climbs can step over their altitude band: RESOLVED (test only)

The bot's finding (its SITL, tier 2): each climb into the low hover waits
for one SIM_STATE.alt sample between 0.25 and 0.5 m above the ground, and
each sample is a poll round trip. Under busy-loop CPU load it failed 6 of
78, all at the stale-reading loop's climb (its arducopter.py:18337,
which both of that leg's variants use), one with samples a simulated
second apart reading 584.29 and 584.69 either side of a 584.34-584.59
band; a variant at SIM_SPEEDUP 5
for just the climb passed 40 of 40 under the same load.

Reproduced here (tier 2). Load: 8 busy loops pinned to CPUs 12-15 with
`taskset`, and the autotest (harness and SITL) pinned to the same four,
so other sessions on the host were not loaded. Unmodified test at
9e086e9d5d, fix binary: 4 failures in 24 runs (1 of 4 in a probe, 3 of
20 in the A/B below), every one "Failed to attain Altitude want 584.47"
after the samples 584.09-584.10 then 584.60-584.65. All three climb sites
failed at least once: the low hover leg twice, the two-flight leg once,
the after-boot leg once.

Fix, following the bot's variant: b91380bbc0 (fixup! f9cae55929) adds
`climb_to_low_hover()` inside FlowFocusHoldAfterLanding, which sets the
speedup to 5 with `context_set_speedup()`, raises the throttle to 1650
until SIM_STATE.alt is 0.25-0.5 m above the ground, centres it, and puts
the speedup back; the low hover leg uses it. cdb9bdc78a (fixup!
9e086e9d5d) uses it for the stale-reading loop. The band, the throttle,
the hover and every check are unchanged, and the hover itself runs at the
original speedup. Slowing the sim also bounds how far a late poll lets
the vehicle climb before the stick is centred, which a wider band alone
would not: the unmodified test's passing runs under load hovered higher
(table).

| tier 2, SITL, fix binary | runs | pass | low hover | stale-reading hovers | their range max |
|---|---|---|---|---|---|
| new test, no load | 6 | 6 | 0.38-0.41 m | 0.37-0.42 m | 0.45-0.50 m |
| new test, loaded (A/B, alternated) | 20 | 20 | 0.38-0.47 m | 0.37-0.44 m | 0.40-0.51 m |
| old test, loaded (A/B, alternated) | 20 | 17 | 0.37-0.54 m | 0.40-0.57 m | 0.50-0.59 m |
| old test, loaded (probe) | 4 | 3 | 0.42-0.48 m | 0.40-0.49 m | 0.51-0.55 m |

The no-load row counts the first check run and five repeats. 0 fusions in
every hover of every passing run. The range max has to stay under the
learned 0.79 m plus 0.05 for the stale-reading legs to mean anything.

Break-the-fix, new test (temporary source edits, rebuilt, restored):

| EKF build | load | two flights, fusions in hover | after boot, fusions in hover | result |
|---|---|---|---|---|
| one-second clear (16506a6866) removed | none | 0 | 45 | fail, intended assertion |
| one-second clear removed | pinned | 0 | 46 | fail, intended assertion |
| both clears removed | none | 44 | not reached | fail, intended assertion |
| both clears removed | pinned | 48 | not reached | fail, intended assertion |
| rest test forced true below the floor | none | not reached | not reached | fail at the low hover: "aiding carried on in a hover below the floor" |

The last row checks that the slowed climb did not weaken the low hover
leg. Every earlier leg passed in each of these runs.

Squash: an autosquash puts b91380bbc0 after f9cae55929 and cdb9bdc78a
after 9e086e9d5d. Checked in a scratch index (no rebase): f9cae55929,
b91380bbc0, 16506a6866, 9e086e9d5d and cdb9bdc78a apply in that order
without conflict and give the fix tip's tree, e21b88ad88. After the squash
f9cae55929 still has the old inline climb in its single stale-reading
leg, which 9e086e9d5d replaces. Commit messages are unchanged; neither
describes how the climb is made.

### A2, the PR description out of date in three places: RESOLVED (draft)

Draft in the session scratchpad (`desc/34292.md`), not applied to the PR.
FlowFocusHoldAfterLanding is now described as failing if aiding stops
through the landing; the "aiding that times out while the vehicle sits on
the floor stays off" paragraph is replaced by zero flow at rest, the
learned reading, its disarm and one-second clears, and the readiness
check now said to apply off the ground below the floor; the ROFM
paragraph gives the padding reason from 121a9b686b's message instead of
reading past the record. Also brought in line with the code (derived from
the source): ROFM is written at the start of every log, so "nothing at
all at the default" is gone; a dead range finder held low now has zero
flow fused through a climb rather than costing aiding, since out of range
low reads as on the ground; quality 0 from the library would now also stop
the zero fusion on the ground. "A default airframe (GNDCLR 0.10) gets
0.15 m, which no flight has used" is dropped: the 2026-10-05 flight flew
FLOW_HGT_MIN 0.15. That flight is now named, with the learned reading
unexercised and the two clears unflown.

### A3, the bot's unchanged notes: DEFERRED

As R2 of 2026-10-12: a landing reading more than 0.05 above both
RNGFNDx_GNDCLR and the reading before takeoff still discards the flow;
the one-second clear adds one way to have no reading before takeoff (no
flow sample stored in the last second before arming); two downward range
finders share the orientation-wide clearance; `rofm_resend` is not
serialised with the flow write path. No change asked. Keeping 16506a6866
and 9e086e9d5d on top is fine by the bot.

### Tests at the fix tip (tier 2)

flake8 on arducopter.py clean, `git diff --check` clean. Copter binary
built at the fix tip (C++ unchanged from 9e086e9d5d). All four flow focus
tests pass in one run: OpticalFlowFocusHeight (landings: 52 and 57 flow
fusions after the bad flow, drift 0.01 and 0.03 m; old range: 83 updates
in 8.4 s), FlowHeightMinTerrainPath (AFI low leg max 0, high leg 62),
FlowFocusHoldAfterLanding (low hover 0 fusions in 64 XKF5 at 0.39 m;
LOITER landings at 0.00 m and 0.19 m ground range; stale-reading hovers
0.41 and 0.42 m, 0 fusions), FlowFocusHoldReleasesWithDeadRangeFinder.
The 14-log Replay is still owed at this code (unchanged by this round).

### Reply draft (not posted)

Thanks, reproduced: with the autotest and 8 busy loops pinned to four cores the unmodified test failed 4 of 24, at all three climbs, each time one sample just off the ground and the next at 0.51-0.56 m. The climbs now share a helper that drops SIM_SPEEDUP to 5 until the hover throttle, as you suggested: 20 of 20 under the same load, 6 of 6 without, and still a fail with 44-48 fusions without the one-second clear or without both clears. The description is updated in the three places, and now covers zero flow at rest, the learned reading and its two clears.

Pushed 2026-10-14: `9e086e9d5d` -> `8cd64105c4` (force): the climb flake fixes folded into the two test commits (test only). No C++ change. Mechanical gate clean. Replies and description not posted yet.

PR description updated and reply to the third AP-Review round posted 2026-10-14 (issue comment 6153655559).

## 2026-10-14: AP-Review round at 8cd64105c4, a Rover fix

(The section above carries 2026-10-14 but was written on 2026-10-13.)

AP-Review (REQUEST CHANGES, one new blocker): an armed Rover with a downward
range finder fused zero flow while it drove. On a Rover the EKF counts the
first turn as a takeoff, and the range finder then reads within 5 cm of its
ground clearance all the time, so every sample took the "resting below the
floor" branch. Reproduced in SITL at `8cd64105c4`: a flow-only Rover with
`FLOW_HGT_OVR` 1.5 and both sensors 1.5 m up read 0.01 m/s driving at
0.39 m/s.

Pushed 2026-10-14 as commits on top (`8cd64105c4..c0498ea0d5`):

- `244d608769` a sample with a declared sensor height (`heightOverride`,
  from `FLOW_HGT_OVR`) skips the focus floor and clears both its flags.
  0.40 m/s after, 2 of 2. Copter cannot reach the branch:
  `FLOW_HGT_OVR` is a Rover-only parameter, so `heightOverride` is 0.
- `a0ab050ad6` the SITL flow model took its range only for
  `height_agl > 0`, so a Rover at zero height saw no translational flow
  however high its sensor; it now uses the sensor's own height. No test sets
  a flow sensor offset, so nothing else moves.
- `c0498ea0d5` `OpticalFlowRangefinderOnGround` (rover.py).

Rejected: the bot's `VehicleClass::GROUND` condition. The EKF playbook rules
out vehicle-specific code, and this PR's own history records the vehicle
class and `get_fly_forward()` gates being tried and dropped. A Rover with a
downward range finder and no `FLOW_HGT_OVR` stays the stated limitation.

Quick review (Codex cold read, framing-free): the bypass left the focus
flags stale if `FLOW_HGT_OVR` was set while armed, and the test passed if
the Rover never moved; both fixed before the push. A first cut of the flag
clearing read `heightOverride` before any sample had been recalled and
tripped SITL's floating point trap (NaN in an ordered compare); it is
guarded by `flowDataToFuse`. `FlowFocusHoldAfterLanding` passes at
`c0498ea0d5`. Description updated, reply posted. Ported to the beta as
topup20.

## 2026-10-16: AP-Review round at c0498ea0d5, the floor out of Rover builds

AP-Review kept the Rover blocker: a flow Rover with a downward range finder
and FLOW_HGT_OVR 0 fused zero flow driving (0.01 against 0.39 m/s), as
did a small Rover 0.14 m up with the default ground clearance; and
FLOW_HGT_OVR set by name on a Copter switched the floor off. It pointed at
upstream precedent for a vehicle-class test (`assume_zero_sideslip()`,
and the Rover-only FLOW_HGT_OVR range override). Decided with the user:
compile-time, not a runtime class test. The whole focus-floor block is
`#if ... && !APM_BUILD_TYPE(APM_BUILD_Rover)` and the FLOW_HGT_OVR bypass
is gone (`b43ace7296`), FLOW_HGT_MIN says Rover does not use it
(`a0e43dce3e`), and OpticalFlowRangefinderOnGround drives three Rovers,
checking the range sits within 5 cm of the ground clearance throughout
and allowing 5 s per message after one GPS_RAW_INT timed out (0.40, 0.40,
0.43 m/s against 0.39; the second fails at 0.01 with the floor built in).
Known limit, in the commit and description: Replay is its own build, so
it runs the floor on a Rover log, like the existing Rover-only override.
Copter focus tests pass unchanged. Pushed as `b582cc7fe7`.

## 2026-10-18: Replay follows the logged vehicle class

AP-Review at `b582cc7fe7` (2026-10-16, COMMENT): Replay is its own build
and kept the focus floor, so a replayed Rover flow log fused zero flow
from the first turn (the floor's `GNDCLR + 0.05` term catches a rover at
its ground clearance whatever `FLOW_HGT_MIN` is; `takeOffDetected`
latches on the first turn over 0.1 rad/s). Its suggested run-time
`dal.get_vehicle_class()` test in vehicle builds is the kind ARCH-17
forbids; the user proposed the class check in Replay only, and ARCH-17
was refined to allow exactly that (aap 1.7.48).

`3917ef38f2` (pushed, fast-forward): under `APM_BUILD_TYPE(APM_BUILD_Replay)`
the floor's in-flight branch runs only for a non-GROUND logged class;
vehicle builds compile it as `true`. Measured on SITL Rover flow logs
recorded with `LOG_REPLAY` (the test's three legs, a local patch to set
it, not committed), XKF1 matched by TimeUS:

| leg | before replayed / flown | after worst speed / position diff |
|---|---|---|
| FLOW_HGT_OVR 1.5 | 0.04 / 0.33 m/s, 4.59 m | 0.023 m/s, 0.09 m (master's override gap) |
| no declared height | 0.03 / 0.34 m/s, 4.64 m | 0.000 m/s, 0.00 m |
| 0.14 m sensors | 0.01 / 0.31 m/s, 4.42 m | 0.000 m/s, 0.00 m |

`check_replay` failed every log before and after: the replay's first EKF
frame is one frame after the flight's, so its in-order pairing mismatches
every message. `test.Copter.Replay` passes with the gate. Reply:
https://github.com/ArduPilot/ardupilot/pull/34292#issuecomment-6257283968;
description gained the Rover/Replay paragraph. Master's Rover-only
`FLOW_HGT_OVR` override has the same Replay gap and could take the same
gate (ROFH carries heightOverride) - a separate PR.

## 2026-10-31: squashed after the flight audit

Pushed `3917ef38f2` -> `3dcdfb487b` (force, 27 commits to 25, same tree; backup `pre-squash/34292-1031`). What folded and what stays on top, and why: `squash-audit-2026-10-31/squash_B.md`.

## 2026-11-02: AP-Review at the squashed head

ACCEPT at `3dcdfb487b` (2026-10-31 22:05), no changes asked.

## 2026-11-03: the focus floor passed on the floor (tester B's 4-inch log 69)

Tester B flew a 4.7.2 build in ACRO (the private analysis repo).
The EKF's horizon ran 6.5-7 deg off DCM in flight and 20 deg on the
ground after landing. In Replay a fresh EKF learned a -1.84 deg/s pitch
gyro bias in the 3 s the vehicle sat on the floor at hover throttle before
liftoff, fusing flow there. The range finder (RNGFND1_MIN 0.08, GNDCLR
0.02) read out of range low, with one Good reading of 0.13 m at 56.99 s.
That is just above this PR's floor of MAX(minHeight, rngOnGnd + 0.05) =
0.10 m, so the floor test passed, and the carried height then stayed at
0.13 m while the vehicle sat still.

Replay (tier 1b), refresh12 `f085ae566f`, scratch patches only:

- Floor minHeight raised from the logged 0 to 0.1 m: identical.
- Flow withheld when no range has been fused and the sensor reads out of
  range low: identical.
- Flow withheld whenever the sensor read out of range low in the last
  0.5 s: the pitch bias spike is gone (GY within +-0.36 deg/s) and pitch
  against DCM falls from 5-12 to 0-4 deg. About 4-5 deg of roll error
  remains.

Open: a sensor reporting below its minimum is the clearest sign of the
floor, and the floor test does not use it once a single reading above the
floor has been taken. Not yet a change on this PR; a fix needs its own
evidence and must not hold flow off for a range finder stuck low in
flight, which the carried-height test exists for.

### Superseded 2026-11-03 (later): the floor held, and its zero did the harm

The account above is wrong. The 0.13 m reading never became a fused range:
the EKF fuses the median of three fresh samples, and ignores
out-of-range-low readings once the vehicle has moved. A Replay printing the
floor decision on every flow sample shows the check holding the whole time
on the floor. It fused zero flow while "resting" (out of range low), and
discarded flow otherwise. No measured flow got through.

Replay results against the -1.99 deg/s pitch bias jump at 57.0-57.3 s:

- The fix proposed above (start the hold on an out-of-range-low report):
  identical to the baseline.
- Zero flow only below 0.1 rad/s of body rate: the jump remains.
- Zero flow scored at a 0.5 m height: the jump remains.
- No flow at all while the sensor reads out of range low: the jump is gone.

So the harm is this PR's resting branch fusing zero flow while the
vehicle, at hover throttle on the floor with the stick moving, slides and
rocks. Out of range low says the vehicle is at the floor, not that it is
still, and armed there is no stillness test in the EKF. Withholding the
zero conflicts with the landing leg of OpticalFlowFocusHeight, which
requires zero flow after an ALT_HOLD landing so aiding does not time out
before disarm. Open: how to tell a vehicle resting after a landing from
one spooled up and sliding before liftoff, without a vehicle-class or
throttle test in the EKF (ARCH-17, ARCH-3).

### Superseded again 2026-11-03 (evening): no harm in flight; a stillness gate tried and dropped

The -1.99 deg/s jump exists only in Replay. Log 69 starts at arming
(LOG_DISARMED 0), so the replayed EKF initialised armed on the floor, about
3 s before the episode, with its bias variances still wide. The flown EKF's
biases held at GX +0.39, GY +0.11, GZ +0.14 deg/s through 54-60 s, and its
5 deg roll error against DCM was there at arming. The log does not show
the resting zero doing harm in flight.

A gate was tried (refresh12 working tree, not committed): fuse the resting
zero only while the IMU reads still, running the onGroundNotMoving test
while armed too. It removed the jump in log 69's Replay and cut the scratch
SITL rocking leg from 71 zero fusions to 7 (hover tilt p90 0.83 to 0.08
deg). OpticalFlowFocusHeight's landing leg still passed.

Replay of the Q25's 11 replayable 4.7.2 logs (5b70a271 boot 36, 308a7e73
boots 43/45, 0cb49e7 boots 49/52/55, c46a09e boots 59/60/69/70, 0e2c977
boot 165), base refresh12 `f085ae566f` against the gate:

- The four c46a09e logs: unchanged (no attitude gap over 0.5 deg).
- The Q25 does not read still on spool-up, and `movedSinceArming` sets
  within a second of it, so the gate stops the resting zero there.
- Boot 45: the flown EKF matches the base Replay at spool-up. It armed
  5 deg off in pitch and 1.4 m/s off in velocity from handling. The first
  two zero fusions overshot into a +2.3 deg/s pitch bias, and the next took
  it back within 0.5 s. With the gate it fused two, stopped, and lifted off
  with the 2.3 deg/s bias and 4-6 deg of pitch error.
- Boot 36: same pattern from a 0.8 deg/s handling bias; 2 deg nose-up
  against DCM for 15 s of flight, where base is within 0.5 deg.
- Boots 49 and 55: worse in flight by about 1 deg for long stretches;
  43 and 52 mixed.
- Aiding after landings is not lost by either build.

So on the floor before liftoff the resting zero corrected a flown EKF, and
harmed only a replayed one. The gate is dropped (Andy, 2026-11-03), and
a vehicle moving on the floor stays the stated limit. Scripts in the session scratch
(`td/cmp_td.py`, `segcmp.py`, `detail.py`).

## 2026-11-10: rmackay9's cut-down version, #35077

rmackay9 opened #35077 on 2026-11-09: `FLOW_HGT_MIN`, the per-sample DAL
value and the in-flight discard from this PR, gated on the EKF's height
above ground, without the ground handling, the dropout hold or the default
floor. In SITL its landing left armed stops aiding and fails the EKF to
LAND 5.8 s after touchdown; this PR's `on_ground()` zero, ported onto it,
keeps aiding. Results, the ported branch and the two comments posted are
in `../35077/README.md`.

## 2026-11-14: ROFM against REPLAY-1

`aap` 1.7.71's REPLAY-1 takes #35077's way: the value rides at the end of
ROFH after three explicit `unused` bytes. That fixes the 44-against-47
size mismatch that made this PR add ROFM, and Replay's short-record copy
(master `9610cb59b7`) keeps older logs replaying. ROFM also needed
`rofm_resend`, because it is written from the flow callback outside
`start_frame()`'s forced write at log start; a field in ROFH, written with
every sample, needs neither. If #35077 replaces this PR the question goes
with it.

## 2026-11-15: the resting zero fused in flight, from range finders reading the floor at height (tier 1, 1b)

The first real flight on record to fuse the resting zero in the air. One
IMU, flow and range finder on DroneCAN, SFD beta `b81f2132` carrying this
PR, `FLOW_HGT_MIN` 0.15, `RNGFND1_GNDCLR` 0.10, Loiter indoors. log21
(1245450/34):

- 357.05-360.70 s: the range finder read 0.00-0.13 m, out of range low
  and Good interleaved, while the vehicle hovered at about 1.6 m (thrust,
  baro and accelerometers normal). It went from 1.64 m to 0.00 m in one
  50 ms sample, with no vertical motion. Every reading passes
  `on_ground()`.
- From 357.80 s the resting branch fused zero flow until 360.7 s. Replay
  through the flown build against the same build with the branch
  disabled: identical to 357.6 s, apart at 357.80 s. In the flight's own
  log `XKF5.FIY` stayed at -84 to -171 on every sample at 357.95-359.2 s,
  the EKF's forward velocity over its height, with `NI` 1-44, so it was
  accepted.
- The flight's EKF held 0.1-0.3 m/s. Without the zero the same EKF,
  coasting on its IMU, reaches 1.28 m/s by 360.6 s. There is no GPS, so
  neither is truth. 0.4 s later the vehicle struck something on its left
  side; that the unseen drift led there is a hypothesis.

The fleet sweep below found two more, both armed, land detector not
landed, at hover throttle: log13 (1245450/60) at 44.67 s since boot, 1.26
m to 0.08 m in VALT; and a second quad's log (2818322/188) whose range
finder read Good 0.019 m while flying at 1-4 m, in six spans over
482-620 s.

Earlier work on the resting zero looked at it on the floor in real logs,
and in flight only in SITL, through the learned rest reading.

### Prototype fix: a range step down is not a landing (`fix/34292-floor-step`, not pushed)

`3379f178f1` on this PR's head `3dcdfb487b`, with its test `e44362285a`.
A landing comes down to the floor, so consecutive range samples differ by
a descent the filter also sees. On each fused range sample: if it is more
than 0.5 m below the last one, beyond the filter's descent between them,
latch; clear when a flow step finds the carried range at or above the
floor; the vehicle is only resting with the latch clear. Below the floor
with the latch set, the flow is held off as in flight, not fused as zero.
A climb the filter saw is not counted. One bool, no parameter, no DAL
change.

Replay, flown build (`f0f91b86`) against the same with the fix applied
(`aafd61f6`): the 369 replayable logs in the local fleet cache and the 7
customer logs, 376 in all:

- 373 replay identically. 153 of the 376 fuse the resting zero while
  armed on the base build (27,816 fusions); the 150 among the unchanged
  hold 27,130 of them, landings and floor spool-ups.
- The three that change are the three false floors above. An
  instrumented copy shows the latch blocking the zero only in those
  spans: log21 357.93-360.73 s, log13 44.73-45.05 s, the second quad's six
  spans. log21 replays exactly as with the branch disabled.

SITL, `OpticalFlowFocusHeight` with a new subtest: hovering at 2 m in
ALT_HOLD with roll held, the range finder reads 0 m for 4 s. Base: 43
zero fusions, EKF velocity 1.55 m/s off the simulator's. Fix: 0 fusions,
0.19 m/s. The landing subtests still fuse the zero after touchdown (46
and 53 fusions, drift 0.01-0.04 m). `FlowFocusHoldAfterLanding` and
`FlowFocusHoldReleasesWithDeadRangeFinder` pass.

Two wrong versions came before it, both caught by the fleet sweep:

- The first moved the floor's `minHeight` out of the flow branch. On the
  PR head `ofDataDelayed` is a stack local, filled only when a flow
  sample is recalled, so this read garbage: SIGFPE in 227 of 376
  replays.
- The second carried the previous range by the filter's height change
  both ways. The filter's height moving 0.5-4.9 m between range samples
  that barely changed, on the ground and in vertical runaways, set the
  latch and blocked the resting zero in 6 more logs. Counting only descent
  removed all six.

Limits, derived from the rule, not measured:

- A step of 0.5 m or less, or a surface rising slowly under the sensor
  (a hand raised under a hover), still reads as a landing.
- Landing on something entered by a step below the floor, or a filter
  that under-reads its descent by more than 0.5 m across a range
  dropout, gets no resting zero, so aiding times out 5 s after
  touchdown, as before this PR.
- While the latch holds the flow off in flight, aiding times out after 5
  s, which is the designed behaviour below the floor in flight.

### 2026-11-15 (later): quick review of the guard, three Codex cold reads

- Round 1 found the latch never released on a landing: a false floor
  that lasts to touchdown kept the zero off on the ground, and aiding
  timed out, the failure this PR fixed. Confirmed in SITL: a new leg
  (floor read from a hover, then landed on) fused 0 times and timed out
  on the first version. The guard now keeps the descent still owed
  (step less 0.5 m), which the vehicle's net descent works off; the leg
  then fuses the zero 47-71 times to disarm.
- Round 2 found successive steps not summed (the larger was kept); now
  every further fall of the range adds to what is owed. It also asked
  for the hover leg to assert no fusions, now done (base fuses 43).
- Disputed, both rounds: two downward range finders compared across
  sensors. This PR's carry and rest reading already share sensors (the
  bot's open note); no fleet log has two.
- Round 3, disputed and left to the author: a surface stepped onto below
  the floor and landed on is held off, as every landing below the floor
  was before the zero. Range and filter state cannot tell it from a
  stuck range finder; fusing the zero there brings back log21's case.
- The release changed nothing in the fleet: 376 of 376 identical to the
  first version, so the three changed logs and 373 identical stand. SITL
  `OpticalFlowFocusHeight`, `FlowFocusHoldAfterLanding` and
  `FlowFocusHoldReleasesWithDeadRangeFinder` pass. Branch
  `fix/34292-floor-step` head `333c8ecf31` (five `amend!` commits to
  fold), not pushed; the SFD beta carries the same change as its topup3.

### 2026-11-15 (evening): the obvious alternative measured, and a hole in the guard from two new flights

For consideration; nothing here is decided.

A gate on the vehicle's own flying state, tried as the simpler design:
the zero only while `dal.get_time_flying_ms() == 0`, which the DAL
already carries and this PR's withheld-time count already reads. One
condition, no state, no parameter, no vehicle-class test, and ANDed with
the range rule it cannot add a zero. Replay of the same 376 logs against
the flown build (`f0f91b86`, gate build `29287fd2`): 150 change. An
instrumented copy counts 10,924 resting-zero fusions blocked, all armed,
8,371 of them more than 10 s into a flight (146 logs): the vehicle on
the floor after touchdown, before its land detector says so. The rest
are at spool-up, where 2026-11-03 found the zero correcting handling
biases. Time with the flow lane more than 1 m/s from GPS over the 150
logs: 10,719.6 s base, 10,809.7 s gated. A minimum flying time cannot
keep the post-touchdown zeros, which come late in a flight. Dropped: it
costs the ground hold this PR exists for, where the guard changes 3 logs.

Two more real flights, hovering over a banister rail (the indoor quads
1245450/239 and 1245450/45, `b81f2132`):

- 239: the range read Good 0.05-0.15 m at 1.6 m for 2.5 s. The resting
  zero fused 29 times at 860.29-862.81 s, and the flight's velocity went
  from 0.5 m/s to zero while the pilot held a roll. The guard latches on
  a fused 1.305 to 0.080 m (the filter moved 0.001 m) and holds off all
  28 samples below the floor; there its Replay matches the build with
  the branch disabled. This log's Replay starts cold at arming with a
  compass in use and its yaw is off, so only the A/B difference is used.
- 45: the rail came in as a fused 1.211 to 0.382 m, which latched, and
  the latch cleared 37 ms later, because 0.38 m is above the 0.15 m
  floor. The 0.38 to 0.25 m and out-of-range-low samples after it fall
  less than 0.5 m each. The range then read NoData for 7 s, which is
  not `on_ground()`, so no build fused the zero (flown, guard and
  disabled Replays identical). Had it read Good under 0.15 m, as on
  1245450/34 and /239, the guard build would have fused it. Instrumented
  with the guard's first version, whose set and clear conditions the
  final one keeps (by inspection).

So the clear on a range above the floor lets an object that enters the
beam in two steps through: a hole found in real data, beyond the limits
listed above.

Candidate, not built or tested: drop that clear and let the owed descent
alone clear the latch. A range that rises again subtracts from what is
owed, so the object leaving clears it, and a vehicle coming down to a
stuck reading still releases it. On /45 every fused sample after the
latch falls, so the owed descent only grows and the zero stays off. It
needs the fleet sweep and both SITL legs again, and a check that range
noise above the floor cannot hold the latch through a landing.

Correction to the status line above ("the SFD beta carries the same
change as its topup3"): on 2026-11-15 the guard moved off the shipping
beta to a trial branch, `SmallFastDrone-4.7.2-beta-34292-step`, so the
beta a client flies stays as it is. The PR branch is unchanged and not
pushed.

### 2026-11-15 (night): the vehicle's landed state instead of the step check, on the SFD trial branch

On the trial branch (`SmallFastDrone-4.7.2-beta-34292-step`, `a2411d8ef7`)
the step check is reverted and the zero also needs
`dal.get_time_flying_ms() == 0`. On Copter that is `land_complete`, the
signal #35105 logs as `vehicle_landed`; the RFRH field is used so that
existing logs replay it. ANDed with the range rule, it can only take a
zero away, and every false floor in flight goes, whatever its steps; so
does the round-3 limit, a surface stepped onto and landed on.

The entry above dropped this gate on the count of zeros it blocks. The
windows say otherwise. After a touchdown they run a median 1.1 s (90th
percentile 2.2 s, 283 windows), at spool-up 0.3 s (1.2 s), and the
longest, 6-15 s, are the second quad's false floors (2818322/188),
which it should block. Within those windows the flow is held off, as
in flight.

Against this beta (Replay `f5e626fa`, gate `d19fdac5`), 376 logs: 150
change. Their time with the flow-aided velocity more than 1 m/s from
GPS: 10,789.8 s without, 10,783.5 s with. Where the land detector never
completes, the gate holds the flow off where the zero was fused, and
aiding drops for 4-8 s on the ground in five logs: two 4-inch quads
sitting at low throttle on a 0.00-0.13 m range (8 s and 5 s), a third
hovering on and off the floor every 10 s, and a 2.5-inch quad's VALT
touch-and-go and long low hover. Eight logs of the 2.5-inch quad lose
aiding drops they had.

SITL on the beta: OpticalFlowFocusHeight, FlowFocusHoldAfterLanding and
FlowFocusHoldReleasesWithDeadRangeFinder pass. The hover leg fuses no
flow (0.21 m/s off the simulator; 43 zeros without the gate); the
landing legs fuse 37, 50 and 45 zeros to disarm, drift 0.04-0.06 m
against 0.01-0.02 m without. On the banister logs it blocks /239's 29
rail zeros.

So it trades the heuristic and its holes for the land detector's lag:
the zero comes when the vehicle says it has landed, and where that is
late or never, the floor behaves as it did before this PR's zero. Under
flight test on the trial branch. The PR branch still carries the step
check and is not pushed.

### 2026-11-15 (late): the landed-state gate on the PR branch, quick review

`fix/34292-landed-v2`: `a11e396498` (the gate, the same line as the trial
branch's) and `51a76219df` (the hover and landing legs, step wording
removed) on `3dcdfb487b`, a fast-forward. SITL in the PR worktree with
its own harness: OpticalFlowFocusHeight (hover leg 0 fusions, 0.21 m/s;
landing legs 42, 45 and 45 zero fusions, drift 0.02-0.04 m),
FlowFocusHoldAfterLanding and FlowFocusHoldReleasesWithDeadRangeFinder
pass; Copter, Rover and Replay build. Mechanical gate clean; the bot's
current review (ACCEPT at `3dcdfb487b`) has nothing open the commits
touch.

One Codex cold read, REQUEST CHANGES, three findings:

- Must-fix, disputed: a GPS-denied Plane without airspeed reads not
  flying in flight, so a false floor still fuses zero. That is the PR
  head's behaviour, which the gate cannot add to; the commit names it.
- Should-fix, noted: `get_time_flying_ms()` reads 0 for the first
  millisecond after the flag sets. One frame at the takeoff edge, with
  the vehicle still on the floor.
- Should-fix, taken: on Sub the flag is the armed state, so an armed Sub
  resting on the bottom below the floor now gets no zero and its aiding
  times out. The first copy of the commit said "as before the floor",
  which was wrong; the message now says what happens, and the
  description draft carries it. Whether Sub should keep the range rule
  alone is open.

Also on refresh17 as topup1 (`6a8352ace0`, SFD record), which replays
identically to the trial branch on all 376 logs.

### Correction 2026-11-15: "more than 1 m/s from GPS" was not against GPS

The figure quoted in the two 2026-11-15 gate entries above ("time with
the flow lane more than 1 m/s from GPS", 10,719.6 s and 10,809.7 s on
the flown build, 10,789.8 s and 10,783.5 s on the beta) is
replay_fleet's `flow_time_over()`: the XKF5 flow innovation times
`HAGL`, the speed by which the flow and the EKF's own velocity
disagree. It needs no GPS and is not checked against one; TD25's
Mission 1, which has no GPS, reports 673 s of it. The numbers stand as
a measure of flow-to-state consistency, not of velocity error. The PR
commit `a11e396498` and the SFD trial branch's `a2411d8ef7` and
`1c98bbd0da` carry the same wrong description, and `a11e396498` also
calls all four false-floor flights indoor, where Mission 1's location
is not known. The posted PR description makes neither claim.

## 2026-11-15: the landed-state gate pushed, and AP-Review asks for a rebase

`fix/34292-landed-v2` (`a11e396498`, `51a76219df`, above) went to the PR
as a fast-forward, `3dcdfb487b..51a76219df`. AP-Review round 17 at
`51a76219df`, REQUEST CHANGES:

- Blocking: the branch conflicted with master in 14 files once #35077
  merged (2026-11-15, peterbarker). FLOW_ALT_MIN already took
  AP_GROUPINFO index 8 and master logs the floor in `ROFH.altMin`, not a
  ROFM. Rebase what master lacks onto FLOW_ALT_MIN, or close the PR.
- Should-fix: the descriptions did not mention the not-flying condition
  (a flying Copter now discards rather than fuses the zero; an armed Sub
  on the bottom discards, as Sub's flying flag is the arm state).
- Minor, carried from earlier rounds: a landing reading more than 0.05 m
  above both references, one rest reading and clearance shared by two
  range finders, `rofm_resend` not serialised.

Not answered on the PR; the 2026-11-18 re-scope below replaced the code
it was about.

## 2026-11-17: the resting zero's flying gate, flown (tier 1 and 1b)

`a11e396498` (the resting zero also needs `dal.get_time_flying_ms() ==
0`) flew on the SFD beta's refresh17 topup1 (`6a8352ace0`, where it is
`703438f743`), on tester A's Q25 on a new board, q25-0021-red01
(2818322/48): VALT indoors, `FLOW_HGT_MIN` 0.08, `RNGFND1_GNDCLR` 0.02,
one lane, no GPS.

Twice, 74.1-81.9 s and 89.2-96.4 s, it skimmed the floor with the range
finder at 0.02-0.07 m. The throttle was 0.30-0.37 against a 0.375 hover
and the attitude followed stick demands within 0.5 deg out to 13.6 deg,
so it was flying and moving, not resting. The land detector never set
`land_complete` (the motors never reached their lower limit), so
`get_time_flying_ms()` counted throughout and the gate withheld the zero:
the samples under the floor were discarded. Under 0.10 m the flow did not
measure the motion (slope 0.19, corr 0.25 against the IMU's 0.5 s
velocity changes of 0.32 m/s rms, `flow_imu_check.py --min-range 0.02`),
though its quality there was 75-104.

Replay (`--force-ekf3`) of the flown tree, against the same tree with
`AP_NavEKF3_OptFlowFusion.cpp` as it was before the gate (refresh17
`d3d1be75e2`):

| | With the gate (flown) | Without |
|---|---|---|
| Relative position valid | 77.99-82.89 s, 96.29-97.59 s | 76.19-87.49 s, 91.29-97.69 s |
| Peak horizontal speed while valid and skimming | 2.09 m/s | 3.19 m/s |

The flown build replays exactly (XKF1 and XKF5, all 1616 rows). Without
the gate the range rule alone fuses zero flow while the vehicle moves,
aiding starts on those zeros, and the position stays valid on the floor
through 91.3-94.7 s. Neither speed can be checked there: no GPS, and the
flow is not measuring. The two runs also part at the liftoff, where the
range read 0.06 m for 0.3 s after the flag set, but only in the unaided
drift that follows.

This is the flight evidence the commit lacked: the changed path ran
(`get_time_flying_ms()` counting while the range finder read the floor)
and the A/B differs there. The commit's other limit, the flow held off
while the land detector lags a touchdown, was not exercised: the flight
ended with a disarm in the air at 1.3 m.

Left open: with the gate, relative aiding restarted at 77.99 s on a
sample at the floor's edge (range 0.06-0.11 m) and then ran 4.9 s with
nearly every sample discarded under the floor. That is the IMU alone,
reported speed up to 2.09 m/s, with a valid position until the quality
latch at 82.80 s. Samples the floor discards do not count toward #34941's
withheld-flow time, so only the ordinary flow timeout bounds such a
stretch.

## 2026-11-18: re-scoped onto #35077 and #35105, two commits, pushed `3f8f6f29c1`

#35077 (FLOW_ALT_MIN, the in-flight discard below the focus altitude)
merged 2026-11-15 and #35105 (a landed Copter is on the ground in EKF3,
so it gets the zero velocity and the flow zero while armed and landed)
merged 2026-11-18. Between them master has the parameter, its DAL value
and the landed zero this PR existed for. The branch was rewritten on
master `321896137f`, which carries both, as two commits, and force-pushed
`51a76219df...3f8f6f29c1` at 14:51Z:

- `059a36a8ee` AP_NavEKF3: while armed, the flow zero (with the flow
  itself) and the stationary zero velocity are withheld where the
  downward range finders read the vehicle at least 0.5 m above
  RNGFNDx_GNDCLR, tilt corrected, or above their range. Any one reading
  lower keeps the vehicle on the ground. `readyToUseOptFlow()` refuses
  withheld flow, as it refuses flow below FLOW_ALT_MIN. No downward
  range finder, one reading out of range low or nothing, or disarmed:
  unchanged.
- `3f8f6f29c1` autotest `OpticalFlowLandedZeroNeedsGround`, four legs:
  a LOITER landing reading 0.2 m keeps aiding to DISARM_DELAY; an
  ALT_HOLD landing out of range low with bad flow does not walk; armed
  with no home reading 0.55 m on the ground keeps aiding; re-armed in
  the air as it falls, the velocity is not pulled to zero. The first
  three pass on master; the last fails there.

Gone from the PR with the rewrite: FLOW_HGT_MIN and its index (master's
FLOW_ALT_MIN), ROFM and `rofm_resend`, the learned rest reading and
`on_ground()`, the dropout hold, the default floor at GNDCLR+0.05,
SIM_FLOW_OFS (#34533, merged), the step guard and the landed-state gate.
The sections above stay as the record of what each measured.

Why the range finder (PR description, inspection): after an in-air
re-arm Copter reads landed for the whole fall, so #35105 puts it on the
ground; with no home set, the height datum reset Copter already does at
arming on master (`AP_Arming_Copter.cpp`) puts EKF3's height at the
clearance, so the flow zero below 0.5 m applies, and in
SITL the IMU stillness test passes at terminal velocity, so the zero
velocity follows. The range finder is the independent signal. 0.5 m is
the height the flow zero already uses, measured from the clearance so a
tall vehicle on the ground keeps the zeros.

SITL, from the PR description at `3f8f6f29c1` (tier 2; not re-run for
this record):

| Scenario | 3f8f6f29c1 | comparison |
|---|---|---|
| Re-armed in the air, range above range at first, fall to 2 m, EKF3 height 0.10 m | worst velocity error 0.35-0.40 m/s | master 1.91 m/s; above range not counted 1.35-1.72 m/s |
| Re-armed in the air, range in range throughout | 0.31-0.33 m/s | master 1.12 m/s; no zero-velocity guard 0.70; no zero-flow guard 1.25 |
| Armed, no home, 0.55 m on the ground, GNDCLR 0.10 | aiding kept | 0.5 m taken absolutely: aiding stopped 5 s after arming |
| LOITER landing reading 0.19 m, GNDCLR 0.10 | aiding kept to DISARM_DELAY | threshold at GNDCLR+0.05: EKF failsafe LAND, disarmed 6.2-6.4 s after landing |
| ALT_HOLD landing out of range low, 2 rad/s bad flow | walk 0.00-0.07 m | out of range low counted as airborne: aiding stopped, walk 0.87 m |

Limits, as the description states them: a driver reporting a lost return
as above range takes both zeros from an armed vehicle on the ground; a
range finder reading more than 0.5 m above a default clearance loses the
zeros armed on the ground (set GNDCLR to what it reads there); after
such a re-arm the flow is still fused against the false height once
takeoff is detected, which #32768's datum keep fixes. With #32768 the
re-arm leg no longer reaches the zero, so whichever merges second
reworks it. Not flown.

AP-Review round 18 at `3f8f6f29c1`, ACCEPT: it re-ran the new test
(passes here, fails on the base EKF at the re-arm leg). One minor: each
sensor is compared against the first Good sensor's GNDCLR, so with two
range finders of different clearances the guard fires only once the
lower is also 0.5 m above the shared value; it only delays the guard,
and "no change needed unless you want it in the Limits list". Not
answered on the PR. GitHub's review decision is still CHANGES_REQUESTED,
from peterbarker (2026-09-04) and tridge (2026-09-09) on the original
FLOW_HGT_MIN design.

Replay: none at this head (see `../REPLAY_LOGS.md`).

On the SFD beta: it still carries the 27-commit FLOW_HGT_MIN version
plus refresh17 topup1. The next refresh takes the two commits on top of
#35077 and #35105 (SFD `prs.txt`, 2026-11-18), which changes the fleet's
floor behaviour and needs flying before promotion.

## 2026-11-18: #35105 merged, and an in-air re-arm (tier 2)

#35105 merged at 07:50Z (`0ef3fa0534`). A landed Copter is now on the
ground in EKF3 while armed, `takeOffDetected` clears, and the existing
pre-takeoff zero (height under 0.5 m) applies after a landing.

The follow-up on #35077 (local `rb35077-34292e`: the resting zero in
`FuseOptFlow()`, judged by the range finder against
`MAX(rngAtStartOfFlight, rngOnGnd)` + 0.05 m and the not-flying flag)
picked onto master `edd2107456` changes nothing on Copter: every leg of
its `OpticalFlowFocusAltLanding` matches master's EKF. LOITER landings
kept aiding to disarm (10.2-10.6 s after land_complete), with 0.19 m on
the ground too; bad flow walked 0.01-0.02 m; landed with the range finder
stepped to 0.19 m, both kept aiding (master's zero has no range
condition). On `ad3f9dd6c3`, before #35105, master's EKF failed the
LOITER leg at 4.6 s after land_complete, and each of the follow-up's two
conditions had a leg that failed without it.

In-air re-arm, flow-only SITL, FLOW_ALT_MIN 0.3: from a 25 m hover
drifting at about 1 m/s, force disarm, re-arm at once, 1.5 s armed in
the air, then recover. Same on `ad3f9dd6c3` and `edd2107456`:

| | STABILIZE, zero throttle | ALT_HOLD, stick 1500 |
|---|---|---|
| re-armed at (range) | 17.5 m / 10.6 m | 20.9 m / 16.1 m |
| vD at the re-arm (EKF / true) | 0.01 / 10.5 m/s, 0.01 / 13.4 m/s | 1.45 / 7.7, 2.15 / 11.1 m/s |
| HAGL one sample later | 0.10 m at 14.0 m and at 6.4 m | 0.10 m at 20.9 m and at 16.1 m |
| vE pulled by zero flow | -0.91 to -0.02 in 0.6 s (true -0.93) | -0.66 to -0.01 (true -0.87) |
| after impact | EKF climbing 10-13 m/s for over 3 s | climbing 6-9 m/s |

The re-arm resets the height datum (vertical velocity zeroed, terrain
put at the ground clearance) because the EKF was on the ground while
disarmed; `takeOffDetected` was cleared then, so the snapped height
brings the pre-takeoff zero. Neither comes from #35105. What #35105 adds
on master: the copter stays on the ground in EKF3 for the whole
re-armed fall (RFRN landed set, `get_time_flying_ms()` 0), and after
impact the stillness test passes on the ground (XKFM OGNM 1) while the
EKF still reports a 13 m/s climb. `rngAtStartOfFlight` is re-latched
during the disarmed fall, so a range check against it would not have
held off the zero; a fixed clearance, or a reference learned only while
still, would (the range read 6-21 m). Probe test and runner in the
session scratch (`probe_rearm2.py.txt`, `rearm_ab.sh`, `rearm_trace.py`).

## 2026-11-18 (later): re-scoped as a range check on the landed zero (tier 2)

Local `rb-34292-v3`, two commits on master `edd2107456`: `eb6935b195`
(AP_NavEKF3: while armed, the pre-takeoff zero below 0.5 m is withheld,
and the flow with it, where the downward range finder reads the vehicle
off the ground: OutOfRangeHigh, or Good and more than 0.05 m above
`MAX(rngAtRestOnGnd, rngOnGnd)`; `rngAtRestOnGnd` learned only while
`onGroundNotMoving`) and `b8fd007ec9` (OpticalFlowLandedZeroNeedsGround).
The earlier `FuseOptFlow()` resting zero and `rb35077-34292e` are dropped.

| leg | this branch | master's EKF | rngOnGnd only | learned while moving |
|---|---|---|---|---|
| in-air re-arm, EKF height 0.10 m, range 7-20 m | 0.23-0.26 m/s off at 1.06-1.08 | 1.11 off at 1.04 | (not reached) | 1.17 off at 1.09 |
| LOITER landing, 0.19 m on the ground | aiding kept to disarm | kept | stopped aiding, LAND at 6.4 s | kept |
| ALT_HOLD, out of range low, bad flow | kept, walk 0.02-0.09 m | kept, 0.01-0.02 m | kept | kept, 0.02-0.07 m |

A leg that stepped the range finder up on the ground while landed was
dropped: in SITL a landed copter is still, so the reference re-learns the
stepped reading, which is right for a vehicle that is on the ground. On
hardware the stillness test fails with the props spinning (35105's
record, finding 1), so the pre-arm reading stands while armed. The
re-arm leg logs, rather than requires, that the zero path was reached, so
it still checks the velocity on a build carrying #32768, where the datum
is kept and EKF3's height is never at the clearance.

## 2026-11-18 (evening): a range check on both zeros, from the clearance (tier 2)

Local `rb-34292-v7`, two commits on master `321896137f`: `aa01d84a19`
(AP_NavEKF3) and `c10bc15ba0` (OpticalFlowLandedZeroNeedsGround).
`rb-34292-v3` and `rb-34292-v4` are kept as backups.

What the review of v3 found, and what replaced it:

- The learned reference was wrong. `rngAtRestOnGnd` was learned while
  `onGroundNotMoving`, and that passes at terminal velocity in SITL (the
  specific force is about 1 g once drag balances weight), so the reference
  learned the in-air reading and the zero returned about 2 s into the fall.
  Proposed as ARCH-28 in aap's RULES_PROPOSED.md: an IMU stillness test
  cannot see constant velocity. The reference is gone.
- With the flow withheld, master's zero-velocity injections (PosVelFusion,
  AID_NONE and the aided "no recent velocity aiding" path, both gated on
  `onGroundNotMoving`) pulled the velocity once the IMU read still: 0.70
  m/s off at 1.05 m/s. Both now take the same range check while armed.
- Out of range high counts as off the ground, and the re-arm leg now
  covers it: RNGFND1_MAX lowered to 10 m before the disarm, re-armed
  straight after without waiting for a heartbeat (0.20 s apart), so the
  first 1.7 s of the 2.3 s from the re-arm to 2 m reads Stat 3 (measured
  on the no-OutOfRangeHigh mutant's run, the same setup).
- A tall mount with the clearance at the default lost aiding on the
  ground. Probe: SIM_SONAR_OFFSET 0.6, RNGFND1_GNDCLR 0.10, no home, armed
  idle in ALT_HOLD. The arm's datum reset puts HAGL at 0.10, and the range
  pulls it back to 0.5 m at 6.8 s (0.16, 0.27, 0.35, 0.41, 0.46 at 0.5 s
  steps). With a fixed 0.5 m the flow was withheld throughout and aiding
  stopped at 5.1 s; master kept it. The check is now `rngOnGnd +
  ON_GROUND_HGT_MAX_M`, measured from the clearance, which also keeps the
  armed zero velocity for a tall mount with its clearance set.

| leg | v7 | master's EKF | 0.5 m absolute | no OutOfRangeHigh |
|---|---|---|---|---|
| LOITER landing, 0.19 m on the ground | aiding kept | kept | kept | kept |
| ALT_HOLD, out of range low, bad flow | kept, walk 0.01-0.02 m | 0.01 m | 0.01 m | 0.02 m |
| armed, no home, 0.55 m on the ground | kept | kept | stopped aiding | kept |
| re-arm, above range at first, fall to 2 m | 0.35 off at 1.37 | 1.91 off at 1.26 | (not reached) | 1.35 off at 1.13 |

Earlier runs of the re-arm leg: in range throughout (RNGFND1_MAX 60),
v5 read 0.31-0.33 off at 1.06-1.10, master 1.12 at 1.05, no zero-velocity
guard 0.70 at 1.05, no zero-flow guard 1.25 at 1.09 (that run also left
the zero region, EKF height to 3.79 m). With the first above-range setup
the re-arm came about 1 s after the disarm and the window held only 8-9
samples, too few to judge; with OutOfRangeHigh the change read 0.45 off
at 1.20 and master 1.28 at 1.08. The GNDCLR+0.05 variant failed the
LOITER landing at 6.4 s (v3) and 6.2 s (v4).

The landing leg now traces the zero region while landed (XKF4 SS bit 10
clear, XKF5 HAGL under 0.5). The re-arm leg requires it, so on a build
carrying #32768 it raises "proves nothing" and needs rework by whichever
PR lands second. OpticalFlowFocusAlt and Replay pass; Copter and Replay
build with AP_RANGEFINDER_ENABLED 0 and EK3_FEATURE_OPTFLOW_FUSION 0.
Probe and runners in the session scratch (`probe_tall.py.txt`,
`ab_tall.sh`, `ab_v7.sh`).

Then `rb-34292-v8` (`476772e023`, `125dbb6637`): Codex found the check
read only `rangeDataDelayed.sensor_idx`, set after three fresh Good
samples, so a downward range finder that had never read Good behind a
forward-facing instance 0 was never consulted. The check now walks every
downward instance: off the ground when at least one has a reading and
each that does reads off the ground; Good below the threshold or out of
range low on any of them keeps the vehicle on the ground. That also
closes the two-range-finder note: one faulty instance reading above
range on the ground no longer takes the zeros alone. Not tested with two
range finders. v8 run: change passes all legs, re-arm 0.40 off at 1.03;
0.5 m absolute stopped aiding on the tall leg; no OutOfRangeHigh 1.72
off at 1.27.

Codex also raised flow withheld from the main filter still reaching
EstimateTerrainOffset() when range arrives (EK3_FLOW_USE 2, GPS in use,
5 m/s or more). Left: it arrives there as the real flow, which against
GPS velocity measures the true height; master gives the estimator the
zero in that state, and passes it a stale sample whenever range comes
without flow.

## 2026-11-19: OpticalFlowLandedZeroNeedsGround on the SFD stack (4.7.3 refresh1)

With #32768 in the stack the no-home leg's arm keeps the height datum
(EKF height 0.54-0.55 m in the first 5 s), so the leg's precondition
fails and it proves nothing. Run past it, the in-air re-arm leg reads
0.64 m/s off at 1.09 m/s (0.40 at 1.03 on this PR's head). The
#32768 x #34292 interaction recorded at the 11-18 push; whichever
merges second reworks the legs.

Measured the same day, the test with its raises turned into progress
lines, three runs each on 4.7.3-beta1 (#32768, neither this head nor
#35105) and on beta2 (both): the no-home leg's EKF height is 0.54-0.55
m on both, and in the in-air leg it stays at 4.4-32 m through every
fall, so no ground zero applies on either. The worst velocity error
is 0.24-0.50 m/s on beta1 and 0.30-0.64 m/s on beta2 at 0.8-1.1 m/s:
the flow navigation's own error after a re-arm, crossing the leg's
half-speed bound by chance. The first leg (LOITER landing left armed)
reaches the zero only with #35105, and passes there. The released
SmallFastDrone 4.7.2 (old head of this PR, #32768, no #35105), run the
same way three times, behaves as beta1: no-home EKF height 0.54-0.55 m,
in-air EKF height 5.2-31.8 m, worst velocity error 0.23-0.45 m/s at
0.95-1.15 m/s, first leg short of the zero. The test arrived with the
re-scope (`3f8f6f29c1`, 11-18), the day after the release was cut, so
no earlier SFD branch ran it. The beta skips the two datum legs with an
early return (`d2d638cf21`); the first two legs run and pass.

## 2026-11-27: rebased onto master after #34941 merged

Merged #34941 (2026-11-26) registers three tests where this PR registers
OpticalFlowLandedZeroNeedsGround: a registration union, nothing else. The
PR's net added and removed lines match the old head's, file by file.

SITL (tier 2): Copter builds; OpticalFlowLandedZeroNeedsGround passed 2 of
3 runs at the new head and once at the old. The failing run's re-arm leg
read 0.36 m/s of velocity error against a limit of half the drift speed,
0.355 at 0.71 m/s; the passing runs read 0.12 at 1.28 and 0.04 at 1.20
(old head 0.21 at 1.12). The limit scales with a drift speed that varies
run to run, so a slow drift leaves little margin. Pushed `3f8f6f29c1` ->
`2fa1398001` (force).

## 2026-12-09: the stuck landing after a high flow climb is back; the re-scope dropped the floor

Found while reworking #34380 (record there, "2026-12-09"). After a 45 s
full-stick climb to about 120 m on flow, a LAND reaches the ground and
then does not disarm: at touchdown the flow sensor spikes to several
rad/s within centimetres of the ground, the EKF fuses it with a height
above ground near 0.1 m, and after minutes of flow-only flight those
samples move the position 1-2 m through its coupling to the velocity
(N 1.0 m and E 1.4 m in 0.7 s with VN/VE under 0.05 m/s in one log).
LAND's horizontal target does not follow, the pitch demand reaches
23-29 deg, and the land detector never completes. This is the stuck
landing traced in September, which `6f1d116306` fixed with a floor at
the range finder's ground clearance plus 5 cm; the 2026-11-18 re-scope
onto #35077 replaced that floor with FLOW_ALT_MIN, which defaults to 0,
off.

SITL (tier 2), scratch probe ScratchFlowHighLanding: eight landings
each from about 120 m, baro and range finder height, with and without
an origin, twice, on #34380's head `893ca338bc`:

| build or setting | disarmed | on the ground, not disarmed after 240 s |
|---|---|---|
| `893ca338bc`, FLOW_ALT_MIN 0 | 4 of 8 | 4 of 8 |
| `893ca338bc` + this PR's `d553bea4b5`, FLOW_ALT_MIN 0 | 2 of 8 | 6 of 8 |
| `893ca338bc`, FLOW_ALT_MIN 0.15 (SITL's 0.10 m ground clearance + 5 cm) | 8 of 8 | 0 |
| `893ca338bc`, FLOW_ALT_MIN 0.3 | 8 of 8 | 0 |

So this PR as it stands does not cover the stuck landing; a floor just
above the ground clearance does. Master's 27 m flow height limit keeps
flights in range, and its landings from there disarmed 8 of 8, so the
case matters once #33585 and #34380 let flow vehicles fly long above
the range. Open, for rmackay9: an automatic floor at the ground
clearance plus a margin when FLOW_ALT_MIN is 0, or a non-zero default,
landing before #33585 and #34380; and whether this PR still earns its
place.

### 2026-12-09 (later): the non-zero default opened as #35614

Andy chose the non-zero default: FLOW_ALT_MIN -1 on Copter and Heli,
read by EKF3 as 0.05 m above the range it holds on the ground at the
range finder's ground clearance. Opened as #35614 (record in
`../35614/README.md`): on `893ca338bc` with its library commits the
eight high landings above disarmed 8 of 8. Whether this PR still earns
its place stays open for rmackay9.

## 2026-11-27 (later): the re-arm leg's drift doubled

Recorded 2026-12-14. `5179acea23` ("autotest: drift faster before the
in-air re-arm in the ground zero test"), committed 2026-11-27 on top of
`2fa1398001` above, went out as a fast-forward. The re-arm leg failed a
working EKF whenever the drift had decayed to a slow speed by the fall: the
estimate stays up to about 0.4 m/s out at any speed, against a bound of
half the speed, so 0.71 m/s failed at 0.36 m/s (0.355 allowed), and
AP-Review saw 3 of 19 runs fail. The leg now builds the drift to 2 m/s
rather than 1 m/s before the disarm. SITL (tier 2, numbers from the commit
message): 4 of 4 runs passed at 1.76-1.96 m/s with 0.23-0.33 m/s of error,
and master without this PR's EKF commit still fails it, 1.74 m/s off at
1.52 m/s.
