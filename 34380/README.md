# PR #34380 - AC_Avoid: do not back away from the optical flow height limit

Analysis archive for [ArduPilot/ardupilot#34380](https://github.com/ArduPilot/ardupilot/pull/34380).
Branch `pr-avoid-flow-ceiling-backup`, head `88277a54a7`, base master
`37ea692edb` (2026-09-12). Two commits. Opened 2026-09-12.

### Head on 2026-10-06: `ff144b7421`

`ff144b7421` (centred-stick leg in `FlowCeilingShortRangeFinder`) pushed
2026-10-06 as a fast-forward of `9a09ef5238`; see "The short-reach band" at
the end.

### Head superseded 2026-11-13: GitHub head `d9116efc7c`

Restacked on #33585's `7b5453dd35`, with the flow height limit lifted
under range finder height too; see "2026-11-13" at the end. Earlier
heads above are left as written.

### Head superseded 2026-12-09: GitHub head `893ca338bc`

Reworked after the 2026-12-09 dev call: the dynamic lift and the
short-reach band are gone, and EKF3 drops the limit on one condition;
see "2026-12-09" at the end. Earlier heads above are left as written.

### Head superseded 2026-12-10: GitHub head `6220b4de84`

Restacked on #35614, which fixes the stuck landing this PR's climbs
expose: #35614's three commits (`60935eaa0d`) sit between #33585's 25
and this PR's own 7, base `9eebb3a8b2` unchanged. The tree differs from
`893ca338bc` by exactly #35614's patch; range-diff marks the own commits
`=`. At the new head copter, plane and replay build, 16 of 17 flow and
fence tests pass (`OpticalFlowFocusAlt` and this PR's own tests among
them), and the 45 s full-stick climb to about 120 m then LAND disarms
8 of 8 (4 of 8 at `893ca338bc`), baro and range finder height, with
and without an origin. The 17th, `ModeFlowHold` ("HEST did not
converge", 10.7 m against 11.3 m true), is the stack's own flake: 1 of 5
on `893ca338bc`, 0 of 5 on `6220b4de84`. See `../35614/`.

## Status (one line)

`adjust_velocity_z()` backed the vehicle down from the EKF optical-flow ceiling
the same way it backs away from a fence breach, so a climb demand became a
descent. Now the ceiling refuses the climb and the vehicle holds altitude; fence
and proximity backup unchanged. Pre-existing on master, not caused by #33568.

### Superseded 2026-09-16 by the removal of the limit

rmackay9 proposed on #33585 (2026-09-15) making above-rangefinder-range flow
navigation the default and removing `get_hgt_ctrl_limit()` and the vertical
avoidance code this PR touched; the user agreed that this PR becomes that
removal. The backup-gating commits are dropped, since with no limit there is
nothing to gate. Local branch `pr-avoid-flow-ceiling-removal`, stacked on #33585
at `e18c7d6fc3`, unpushed; see "Repurposed as the height limit removal
(2026-09-16)". The status above is left because it records what the pushed PR
still says and why the backup was wrong.

## How it was found

Out of the #33568 review. That round claimed the relative-aiding fallback would
"command a copter that loses GPS at 100 m down to ~20 m AGL". Tracing it with a
dataflash probe (see `../33568/`) showed the EKF does publish the limit, that
`AC_Avoid.cpp:459` is its **only** consumer in the tree, and that nothing happens
at all in a hover because `adjust_velocity_z()` returns on a zero climb demand
(`AC_Avoid.cpp:418-421`). With a climb demand it was worse than the round said.

## The defect

`adjust_velocity_z()` collects a maximum-altitude limit from three sources - the
`ALT_MAX` fence, `AP_AHRS::get_hgt_ctrl_limit()`, and the proximity sensor's
upward distance - keeps the closest, and applies one response: clamp the climb
rate to zero, then compute a backup speed at `AVOID_BACKZ_SPD` (default 0.75 m/s)
that drives the vehicle back under the limit.

Backup is right for the fence and proximity, which the vehicle has entered and
should leave. The flow ceiling is a "do not go higher" constraint with nothing to
leave, so the backup turns a climb demand into a descent.

The fix records whether the binding source allows backup - set for fence and
proximity, clear for the EKF limit - and gates only the backup on it. The climb
clamp still applies to all three.

## Measurements

SITL copter holding station above the ceiling, full up stick for 8 s:

| build | altitude |
|---|---|
| master (default avoidance) | 25.3 -> **18.7 m** (and 50.5 -> 32.3 m in the #33568 rig) |
| this PR | 25.2 -> **25.2 m** |
| `AVOID_ENABLE = 0` | +7.4 m, climbs normally |

`MaxAltFenceAvoid` and `MinAltFenceAvoid` pass on the committed branch, which is
what holds the fence behaviour.

## The test

`FlowCeilingDoesNotBackUp` flies optical flow with **no GPS**, so the filter is in
AID_RELATIVE on master without needing #33568. It climbs to 25 m under a ceiling
derived from `RNGFND1_MAX = 60` (41 m), then drops `RNGFND1_MAX` to 20 in flight
so the ceiling (13 m) sits below a vehicle already established above it, and
applies full up stick.

Shrinking the range finder limit in flight is the essential trick: you cannot get
above the ceiling by climbing, because the ceiling is what stops the climb.

Fails on master with "flow ceiling drove the vehicle down against a climb demand
(25.3 -> 18.7 m)".

## Exposure, for reviewers who ask whether it matters

- `AVOID_ENABLE` defaults to `STOP_AT_FENCE | USE_PROXIMITY_SENSOR`
  (`AC_Avoid.h:19`), so it is on out of the box.
- Neither bit gates the height-limit block; only the function-level
  `_enabled == AC_AVOID_DISABLED` does. A user who enabled avoidance only for the
  fence inherits the flow ceiling.
- `get_avoidance_adjusted_climbrate_ms()` is called by ALT_HOLD, LOITER, POSHOLD,
  FLOWHOLD, CIRCLE, ZIGZAG, AUTOTUNE and GUIDED velocity control.
- #33568 widens the population: before it, only vehicles that boot without GPS
  reach AID_RELATIVE; after it, a GPS-booted vehicle that loses GPS does too.

## Rejected alternative

Narrowing the EKF gate in `getHeightControlLimit()` so the ceiling does not apply
after a GPS-to-flow fallback. Rejected because it removes the protection where it
is most needed (a vehicle that lost GPS high has no valid flow height), because
`getEkfControlLimits()` gates its speed limit and gain detune on the same
`AID_RELATIVE` and splitting them is incoherent, and because the designed escape
already exists - the ceiling is dropped when terrain data is valid. The defect is
the backup, not the ceiling.

## Repurposed as the height limit removal (2026-09-16)

Why: rmackay9's comment on #33585 (2026-09-15T23:30Z) proposed making the
behaviour of #33585's bit 5 the default and deleting the limit. The reply on
#33585 (2026-09-16 16:00Z) agreed, with three caveats (uneven ground under the
frozen terrain offset, EKF2 losing its limit with no above-range mode, and flow
sensor quality with height), and said this PR stacks on #33585 because removing
the ceiling first lets a default-configured flow vehicle climb into the failsafe.

### What is removed

`AC_Avoid::adjust_velocity_z()` was the only consumer of
`AP_AHRS::get_hgt_ctrl_limit()` anywhere in the tree (grep over all vehicles,
libraries, AP_Scripting bindings and docs, AP_DAL, Replay, GCS_MAVLink and
Tools found no other reference). Removed, one subsystem per commit, consumer
first so every commit builds:

| commit | what |
|---|---|
| `4b94a1b529` | AC_Avoidance: the EKF limit source in `adjust_velocity_z()`, and its now-unused `_ahrs` local; fence and proximity code unchanged |
| `645928ddff` | AP_AHRS: `get_hgt_ctrl_limit()`, the `control_height_limit_m/_valid` estimates fields, the NavEKF2/NavEKF3 backend writes and the commented placeholders in DCM, External and SIM |
| `0bc9d8351a` | AP_NavEKF3: `getHeightControlLimit()` (frontend and core); the EK3_OPTIONS bit 5 description loses its sentence about terrain data removing the limit. `terrainAltUsable()` stays, it has two other callers |
| `6fadf4e0bb` | AP_NavEKF2: `getHeightControlLimit()` (frontend and core) |
| `dc841b8fd1` | autotest: OpticalFlowLimits climbs past the rangefinder range; EK3_OptflowAssumeFlatGnd drops `AVOID_ENABLE 0` |

SITL builds of copter, heli, plane, rover, sub, blimp, antennatracker and Replay
are clean with no warnings. Mechanical gate clean.

### Measured (SITL, 2026-09-16)

Temporary probe test, not committed: flow-only copter with no GPS, default
`AVOID_ENABLE` (3), `RNGFND1_MAX` 40 (old limit 27 m), take off in ALT_HOLD, 10 s
in LOITER, full climb demand for 60 s or to 60 m, 25 s hold, LAND.

| build | EKF origin | max alt | relative position | outcome |
|---|---|---|---|---|
| #33585 head `e18c7d6fc3`, limit in place | no | 27.1 m | valid | capped |
| removal `6fadf4e0bb`, bit 5 clear | no | 60.2 m | lost at 49.7 m | no failsafe: `ekf_check()` returns without an origin |
| removal, bit 5 clear | yes | 53.1 m | lost at 49.5 m | "EKF variance: position lost", EKF failsafe to LAND at 51.4 m |
| removal, bit 5 set | no | 60.2 m | valid (flags 0x12f above range) | no failsafe |
| removal, bit 5 set | yes | 62.0 m | valid | no failsafe |

The bit-5-clear row with an origin is the reason for stacking on #33585.

OpticalFlowLimits at `dc841b8fd1` passes (highest altitude 59.5 m). Revert
evidence: the same test on #33585 alone fails "Climb stopped at 27.1m"; on the
removal with bit 5 cleared it fails "Relative position lost at 51.2m". Also
passing at `dc841b8fd1`: EK3_OptflowAssumeFlatGnd (now at default avoidance),
MaxAltFenceAvoid, MinAltFenceAvoid, OpticalFlow, and Copter Replay (its optical
flow bit flies OpticalFlowLimits). OpticalFlowGPSLossAiding is not on this stack.

### Open: LAND after a high flow climb did not disarm

Traced 2026-09-16 in `../34292/` ("The stuck flow landing" and "The hold and the ground clearance floor"): phantom flow fused below the ground clearance at touchdown after a long above-range flight, stuck 5 of 5; not avoidance (`AVOID_ENABLE 0` stuck 2 of 3 in wind); master fuses the same samples but disarmed 8 of 8 in-range. Fixed on #34292 at `6f1d116306` with no user settings: a floor 5 cm above the ground clearance plus a hold after the rangefinder drops out low, 5 of 5 disarmed on this stack (and 5 of 5 with `FLOW_HGT_MIN` 0.3 and `RNGFND1_MIN` 0.2, where the unheld gate stuck 2 of 5). The draft body's landing item now says so and recommends #34292.

Observed, mechanism traced from the dataflash, cause of the configuration split
not established (tier 2 symptom, tier 3 for why).

| build | avoidance | LAND after the 60 m climb |
|---|---|---|
| removal, bit 5 set, no origin | default | not disarmed in 180 s |
| removal, bit 5 set, origin | default | not disarmed in 150 s (2 of 2) |
| #33585 head, bit 5 set, origin | `AVOID_ENABLE 0` | disarmed after 58 s (3 of 3) |
| removal, bit 5 set, origin | `AVOID_ENABLE 0` | disarmed after 58 s |

In a stuck run the descent was normal, but at touchdown the EKF position
estimate stepped about 1.4 m east (PE -7.62 to -8.99 m) while the LAND target
stayed at -7.42 m. The horizontal controller demanded up to 30 deg of pitch on
the ground, and `update_land_detector()`'s `large_angle_request` (above 15 deg)
reset the counter every cycle, so `land_complete_maybe` never set and
`NE_soften_for_landing()` (`ArduCopter/mode.cpp:785`) never relaxed the target.
In the good run the step was smaller, the target was softened within about 1 s
and the vehicle disarmed. The land path makes no avoidance call, and these SITL
runs are close to deterministic (the trajectories agree to centimetres), so the
3-against-4 split is weak evidence that avoidance is involved. The #33498 round
of 2026-09-15 saw the same symptom (a 30 deg demand held on the ground, no
disarm) in LAND with a flow scale error on an unrelated branch. It is not caused
by the removal code, but the removal makes high flow flights with avoidance on
reachable, so it needs tracing before this merges.

### Drafts (not posted)

Title "AC_Avoidance: remove the EKF optical flow height limit", body and a
repurpose comment in the session scratchpad.

### Superseded 2026-09-30: partial removal plus the backup fix

The full removal above (6fadf4e0bb .. dc841b8fd1, and a 2026-09-30 redo)
was dropped after /pr-review. With #33585's fallback now gated at the limit
height, removing the limit outright regressed two configurations (tier 2,
SITL climb probe, 40 m range finder, full climb stick in LOITER):

| config | master | full removal | this design |
|---|---|---|---|
| POSZ=2, no origin | 27.1 m | rel pos lost ~44 m, climbed 169 m, no failsafe | 27.3 m (limit kept) |
| POSZ=2, origin | 27.0 m | held (terrain) | held to 172 m (terrain) |
| baro, no origin | 27.1 m | held to 172 m | held to 172 m |
| baro, origin | 27.1 m | held to 170 m | held to 172 m |

EKF2 has no above-range navigation, so it keeps its limit.

Now (branch pr-avoid-flow-ceiling-d on #33585 fa7505fd32): 59034da702 the
original backup fix (still needed: a GPS vehicle falling back to flow at
altitude under #33568 never measured the ground, so it keeps the limit while
above it), a28120dea9 EKF3 publishes the limit only when neither terrain data
nor a terrain offset measured this flight is available, 3c3f1bf363 +
a151f7b5dd tests. FlowCeilingDoesNotBackUp now uses POSZ=2 (the original
baro setup measures an offset, so gets no limit); fails without the backup
fix (25.3 -> 18.8 m). OpticalFlowLimits climbs past 51 m; fails with the
limit always applied (27.2 m). Replay passed 2/2 after two harness MAVLink
timeouts (one on the flow-free BodyOdom bit, one before any flight).

Pushed 2026-09-30 after autosquash (tree identical to the reviewed head): #33585 head adb78f41cb (ground effect fix folded into 656483fc61), #34380 head 219075df1e. Descriptions rewritten; comments posted on #34380 (reply to rmackay9), #33585 and #33568.

## Decoupled from #33478, AP-Review round 3 fixed (2026-10-01)

#33585 rebased onto master 26c7363f64 without #33478 (head 9bfb10b15b, 15 commits). The coupling was textual only: bit 5 sat beside #33478 bit 4 in the EK3_OPTIONS enum and parameter text, and the tests sat beside EK3_AglKfVelForVelD. Applied alone, copter and plane build and all seven #33585 tests pass.

AP-Review round 3 (head adb78f41cb): B1 the height limit was lifted by default on terrain data (getHeightControlLimit used terrainAltUsable); now lifted on terrain only with bit 2. Leg: TERRAIN_ENABLE=1, default avoidance, 8 m range finder, full climb stops at the gate; without the fix 36.8 m. I1 origin altitude error carried the terrain gate: the fallbacks now need every available HAGL (measured offset and database) over the gate (aboveFlowHgtLimitAllSources). Leg: no GPS, origin +10 m, range lost at 2.5 m must drop rel pos; held without the fix. I2 (database below gate vetoes flat ground) closed by the same check, by reading only. I3 velTestRatio fixed in #33478, not carried here any more. N1 description wording. Range finder height source (POSZ=2) measures no offset, so the database decides alone there - disclosed.

#34380 restacked (head 571ed7318c, 3 commits); its EKF hunk supersedes the bit 2 test on the limit; the B1 leg there asserts the climb passes 15 m with rel pos held. Regression on both heads: 12 tests pass incl. Replay. Feature-off builds (AP_RANGEFINDER_ENABLED, EK3_FEATURE_OPTFLOW_SRTM) pass. Descriptions updated; reply to AP-Review and merge-order note on #33568 posted.

## v4: limit lift narrowed (2026-10-01, local, not pushed)

Branch pr-avoid-flow-ceiling-v4 (../rv-34380) on #33585 v4: 07f24cf90b EKF, 3fccfcea32 tests.

Codex cold read (tier 3, accepted): lifting the limit on gndOffsetMeasured && flowScaleHgtUsable() let a vehicle that measured ground on baro, then switched to range finder height, climb out with a fallback that would refuse (lastGoodRngMeas stays short while range height inhibits EstimateTerrainOffset). Now lifted only when flatGroundAssumed(), or gndOffsetValid && flowScaleHgtUsable() && activeHgtSource != RANGEFINDER && limit above its 1 m floor.

Tier 2: OpticalFlowLimits passes (past 51 m, rel pos held 10 s); fails with the limit never lifted. FlowCeilingBacksDownIntoRange passes (rel pos back at 16.8 m); fails (no rel pos within 60 s) with the RANGEFINDER exclusion removed. Test moved so it no longer splits the MaxAltFence comment.

Accepted trade-off, disclosed: past the 10 x bound the limit returns, but AC_Avoid only backs down against a climb demand, so a hovering vehicle stays without rel pos (failsafe acts with an origin).

## Review of 2026-10-02 answered locally (2026-10-03)

Local branch `fix/34380` on PR head `fe5288ab4d` (stacked on #33585's
pushed head), two new commits plus fixups, not pushed.

- Short-reach range finder: getHeightControlLimit drops the limit only once
  lastGoodRngMeas reaches the fallback threshold (limit + 1 m = 0.7 x max);
  between limit - 0.5 m and that threshold the limit is raised by 1.5 m.
  First attempt (drop at limit - 0.5) left the band: both reviewers caught
  it, and a 27 m reach still climbed to 37.9 m.
- Rejected: aligning #33585's fallback threshold with the limit. Its test
  "A short range finder that fails in range drops it" relies on the 1 m band
  to tell an in-range failure from a climb-out.
- SITL, RNGFND1_MAX 40, full climb ALT_HOLD, FlowCeilingShortRangeFinder:
  reach 25 m: 36.1 m at head, 27.2 m fixed; reach 27 m: 37.9 m first fix,
  28.7 m fixed (bounds 27.8-30.5). OpticalFlowLimits (past 51 m),
  FlowCeilingBacksDownIntoRange, EK3_OptflowAboveRangefinder,
  EK3_OptflowAnchoredTerrain pass.
- flatGndEngaged not re-armed: already fixed in #33585 locally
  (f7956a74cd, 2 s of unbroken range ends the fallback).
- Open (Codex, unconfirmed): no hysteresis at the two thresholds; the vehicle
  is below both published values at each, so it only changes climb shaping.

Pushed 2026-10-03: fe5288ab4d -> d405a9bca8 (force, restacked on 6034b82053; 2 pushed commits identical patch-ids). Combined-stack test found the restored #33585 leg "Terrain data does not lift the height limit without bit 2" climbing to 37.2 m under this PR: it tested the fallback, so a new commit flies it with the range finder as height source. All 8 flow tests pass on the stack.
Reply posted 2026-10-03: https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-5973644606

## The short-reach band: kept, and tested with the stick centred (2026-10-06)

AP-Review at `9a09ef5238` still blocks on it: with `RNGFND1_MAX 40` and a
sensor that really reaches 27.5 m, the limit is raised to 28.5 m, the raise
lapses once the return goes, the fallback needs 28 m, and AC_Avoid never
pushes down, so a centred stick in the band loses relative position where
master holds 27 m.

Decision (2026-10-06): keep the raise. The case needs a range finder that
cannot reach 70% of its own `RNGFND1_MAX`, i.e. configured wrongly for the
airframe; with `RNGFND1_MAX` at its real reach the limit, the raise and the
fallback line up.

Rejected: bringing the vehicle back into reach when the raise lapses with no
climb demand (the bot's remaining route). It means AC_Avoid descending on its
own, a behaviour change outside the EKF, for a misconfigured sensor.

`ff144b7421` adds the leg (SITL, head `9a09ef5238` + the leg): reach 27.5 m,
climb past it, centre the stick 20 s. Held 28.2-28.6 m; relative position
lost at 28.6 m. The other two legs unchanged (25 m reach: highest 27.1 m,
lost at 27.1 m; 27.5 m reach at full stick: highest 28.4 m, kept). The leg
asserts the hold (within 1 m), not the loss, so a later fix does not fail it.

Reply posted 2026-10-07 asking for a maintainer's view on accepting the band:
https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-6039251667

## 2026-10-08: AP-Review still REQUEST CHANGES at `ff144b7421`

It now asks for explicit maintainer acceptance of the band (the reply asks
for it) or a fix. Its minor point - the centred-stick leg never asserted
the loss it documents - is done in `c982c2d7f6`: both short-reach legs
(25 m and 27.5 m centred) now require relative position to be lost, so the
leg pins the accepted behaviour exactly and a fix must update it. SITL:
25 m reach lost at 27.1 m; centred, held 28.3-28.6 m and lost at 28.6 m.

## 2026-10-08: squashed after flight test

Head c982c2d7f6 -> c436f781dc, 14 -> 2 commits on the same base, content identical
(empty diff against the pre-squash head); every commit builds on its own. Rebased onto the squashed #33585.

- 0b7942a9f6 AP_NavEKF3: no flow height limit where flow nav carries on above it
- c436f781dc autotest: flow height limit tests

## 2026-10-11: AP-Review round at c436f781dc, fixes

AP-Review round 11 (2026-10-09, REQUEST CHANGES) at `c436f781dc`: the
squash is tree-identical, CI's only failure is an unrelated stm32h7 gradle
fetch. Three points.

- Short-reach band (RNGFND1_MAX 40, a 27.5 m reach let up to 28.5 m, loses
  relative position there with the stick centred, where master holds 27 m
  in reach): still blocking for the bot. DEFERRED to the maintainers. Our
  2026-10-07 reply (issuecomment-6039251667) asked for a maintainer's view
  on accepting the band; as of 2026-10-11 no maintainer has commented or
  reviewed since (issue comments, review comments and reviews checked).
  The bot's own counter, that a correctly set maximum does not rule the
  band out because reach also falls on poor surfaces, is unanswered.
- The 2 s checks that end a return run on raw range samples, including
  gate-rejected ones (bot, extracted-code probe only, not flown). Not a
  regression (master behaves the same) and the lines are #33585's
  (`784c750af1`). DEFERRED; no change this round.
- Stale commit text: RESOLVED by amend! commits on local branch
  `fix/pr-avoid-flow-ceiling-backup` (on `c436f781dc`, not pushed, tree
  unchanged):
  - `2f2c9b3f8e` for `0b7942a9f6`: the message said "The limit comes back
    there once the range data has been stale for 5 s" for a range finder
    whose reach is short of 0.7 x its maximum, but the code
    (`AP_NavEKF3_Outputs.cpp:123-128`) raises the limit only within 0.5 s
    of a fusion, so for that case it comes back 0.5 s after the ground
    stops being measured; 5 s (the terrain offset's validity) applies only
    where the fallback is refused or ends. Rewritten as one description of
    the final code: no limit once the last fused range reaches the
    fallback's threshold, the 1.5 m raise within 0.5 s of a fusion, the
    accepted band, and where the limit stays. The stub paragraph "say what
    the raised flow height limit costs ... Comment only" is folded into the
    band paragraph. Numbers kept are the ones recorded on 2026-10-06 (25 m
    reach 27.1 m; 27.5 m reach 28.4 m, kept) plus the raise-held-while-stale
    mutation (lost at 28.7 m) from the old message.
  - `e110db867f` for `c436f781dc`: the message gave 27 m reach bounds
    (27.8-30.5 m) the test no longer uses and six concatenated subjects.
    Rewritten from `arducopter.py` at the head: reaches of 25 m (stop by
    29 m, must lose relative position) and 27.5 m (full stick: above the
    27.6 m floor, under 30.5 m, back in reach, relative position kept;
    centred: under 29.5 m, height held within 1 m, relative position
    lost), each out of reach for over 1 s on the RFND log.
  - `9c46221458`, `26306dfaee`: the same two amend! commits as #33585's
    `fix/pr-optflow-flat-ground` (`eff570bf06`, `6c3b9377c1`) for
    `784c750af1` and `b0c3cb87ce`, with byte-identical messages, so both
    branches squash to the same text. They drop the kept fixup subjects
    and make `784c750af1` consistent: it said "Vehicles without optical
    flow are unchanged" two paragraphs before the terrain-state carry on
    height resets, which applies to any vehicle fusing a range finder into
    the terrain state; it now says the fallback and anchoring need optical
    flow and the carry applies with or without it.

The other commits on the stack (`4c036f5be8` AP_DAL, `0e008302ec`
AP_NavEKF) were read against their diffs and need no change. No build or
SITL run this round: commit text only. The #33585 record was not edited
this round.

Pushed 2026-10-11: `pr-avoid-flow-ceiling-backup` `c436f781dc` -> `732913562e` (force, autosquashed), 6 commits on #33585's 7f5f8ffe85; the shared commits are #33585's own; final tree unchanged. Mechanical gate (/pr-review checks, with the new squashed-subject scan) clean. PR replies drafted, not posted.

Reply to the AP-Review round posted 2026-10-11 (issue comment 6110171287), the text drafted above.

## 2026-10-12: AP-Review round at 732913562e, fixes

AP-Review round 12 (REQUEST CHANGES) at `732913562e`: tree identical to
`c436f781dc`, only the messages changed, and the bot accepts those. Two
points.

- Short-reach band: unchanged and still blocking for the bot. DEFERRED
  to the maintainers; not addressed this round, by instruction. New in
  the bot's text: at full stick in the band the vehicle cycled
  27.1-28.4 m every 3.6-3.9 s, out of reach 68% of the time, so letting
  go mid-climb is likely to leave it above the reach (the bot's own
  inference from that split, not flown by us).
- The 2 s that ends a brief return, and the 500 ms break that restores
  the saved ground, were timed on raw range samples, including ones the
  terrain innovation gate rejects. The bot has now flown it: at 21 m,
  0.2 s of a fused 1.76 m return then 3.5 s of rejected 7.3 m readings
  dropped the saved ground, left height above ground at 1.8 m and lost
  relative position; cut to 1.3 s the sequence restored 21 m. RESOLVED
  on local branch `fix2/pr-avoid-flow-ceiling-backup` (on `732913562e`,
  not pushed), two new commits; #33585 is untouched, although the lines
  are its (`784c750af1`). This supersedes the DEFERRED status the
  2026-10-11 section gave this point.
  - `4c3f1a7724` AP_NavEKF3: `terrainRngFuseTime_ms`, set where a range
    reading passes the gate in `EstimateTerrainOffset()`;
    `updateFlatGroundAssumed()` times the 500 ms break and both 2 s
    checks on it, except with the range finder as the height source,
    where nothing is fused into the terrain state and
    `rngValidMeaTime_ms` is used as before. `gndHgtValidTime_ms` was not
    reused: flow terrain fusion (EK3_FLOW_USE 2 with GPS) refreshes it
    too, and the restore winds it back. The run restarts if a height
    source change moves the time backwards, which would otherwise wrap
    the unsigned subtraction (derived from the source, not exercised).
  - `7aa5017103` autotest: a leg in EK3_OptflowAboveRangefinder flying
    the bot's sequence (8 m range finder, about 21 m, 1.76 m for 0.2 s
    then 7.3 m for 3.5 s, both set from the measured altitude).

Measured (SITL, tier 2, 2026-10-12). The sequence comes from
`SIM_SONAR_SCALE` sets that do not wait for the acknowledgement, so the
phases ran longer than requested; lengths are from the RFND log.

| build | obstacle read | 7.3 m read | XKF5 with the obstacle held against 7.3 m | height above ground after | relative position |
|---|---|---|---|---|---|
| `732913562e` + leg (no fix) | 0.4 s | 3.6 s | 37 | 1.8 m | lost 5.2 s after the obstacle's last reading |
| fix | 0.1 s | 3.8 s | 4 | 7.3 m | held |
| fix, regression run | 0.5 s | 3.7 s | 3 | 7.3 m | held |

The no-fix row is the break-the-fix run: the pre-fix binary with the
leg, the other legs skipped by a temporary edit; it failed at the
intended assertion ("the obstacle was left as the ground: height above
ground 1.8 m at 21.2 m up"). XKF4.SS lost horiz_pos_rel at that time.

With the fix the bot's sequence does not end at 21 m. The obstacle is
undone 0.6 s after its last reading (one XKF5 record at 21.26 m), then
the next 7.3 m reading resets the terrain state (over 5 s since the
saved ground's last fusion), is fused, and after 2 s the lower surface
is the ground: 7.3 m, relative position held after the offset times
out (7.3 m is over the 5.6 m re-engagement threshold). A return over
2 s is the ground by design, so the leg asserts that the obstacle is
not left as the ground and that relative position holds, not which
surface is kept. A leg asserting the saved ground kept needs the 7.3 m
readings under 2 s once judged afresh but over 2 s in total, a window
of about 0.3 s that the parameter-send jitter above cannot hit
reliably; not added.

Considered and not taken (inspection only, not measured): keeping the
500 ms break on raw samples and timing only the 2 s on fused ones would
have restored 21 m for the bot's 3.5 s sequence, but holds the obstacle
as the ground, scaling flow by 1.8 m over a surface 7.3 m down, for as
long as rejected readings keep arriving, up to the 5 s terrain reset.

Regression at `7aa5017103` (SITL, 2026-10-12), all pass:
EK3_OptflowAboveRangefinder (brief returns 0.4/0.7/1.8/1.6 s, height
above ground after 20.9-21.3 m; bound drop 212 m at 21.2 m),
EK3_OptflowAnchoredTerrain, EK3_TerrainStateFollowsHeightReset,
EK3_TerrainStateFollowsDatumReset, EK3_TerrainStateHeldOnDriftReset,
FlowCeilingBacksDownIntoRange (back at 16.8 m),
FlowCeilingShortRangeFinder (25 m reach lost at 27.1 m; 27.5 m reach
28.4 m, kept; centred, held 28.4-28.5 m, lost at 28.5 m),
OpticalFlowLimits, OpticalFlow, EK3_OptflowTerrainScaleHeight, Replay.
Replay's first attempt died on a GLOBAL_POSITION_INT timeout in its GPS
bit, after 96 s spent building Replay alongside other sessions; it
passed on rerun. Copter, plane and rover build. flake8 clean.

Not run: Replay of log308 (the REPLAY_LOGS.md row for #33585 is still
owed), feature-off builds, hardware.

Pushed 2026-10-13: `732913562e` -> `7aa5017103` (fast-forward): `4c3f1a7724` (flat-ground return timed on fused readings), `7aa5017103` (its test). #33585 untouched. Mechanical gate clean. Replies not posted yet.

Reply to the second AP-Review round posted 2026-10-13 (issue comment 6134597960).

## 2026-10-14: AP-Review round at 7aa5017103, fixes

AP-Review round 13 (REQUEST CHANGES) at `7aa5017103`. It confirms the
timing fix (`4c3f1a7724`): flown at that head, 7.3 m and relative
position held 5 of 5; with its library files reverted, 1.8 m in 2 of 2.
Local branch `fix4/pr-avoid-flow-ceiling-backup` on `7aa5017103`, not
pushed; #33585 untouched:

- `d5213772b5` fixup! for `7aa5017103` (test only)
- `e68fe021f8` AP_NavEKF3: note that a position reset leaves the ground
  location (comment only, new commit)
- `6aee91bd96` amend! for `7aa5017103` (message)

Findings:

- Short-reach band (RNGFND1_MAX 40, a 27.5 m reach let up to 28.5 m,
  centred stick holds 28.3-28.6 m and loses relative position where
  master holds 27.2 m): unchanged, still blocking for the bot. DEFERRED
  to the maintainers; no maintainer view yet. The description draft now
  states it in the summary for a maintainer to judge.
- The gate leg can pass without the fix: RESOLVED in `d5213772b5`. Past
  5 s after the obstacle's last fused reading a lower reading resets the
  terrain state to 7.3 m whatever was held, so a long run of lower
  readings passes the height-above-ground check with or without the fix.
  The leg now (a) asserts the obstacle is held against the rejected
  readings for under 1 s, timed from the first to the last XKF5 row with
  HAGL < 3 m and rng 6.3-7.9 m, and (b) flies the sequence again, up to
  three attempts, when the obstacle is read over 1.5 s or the lower
  readings fall outside 2.5-4.5 s. After each flight it re-sets
  SIM_SONAR_SCALE with an acknowledged set, so a lost unacknowledged set
  cannot carry into the next attempt. Why the bot's control run had
  11 s of lower readings was not established; 3.5 + 8 s (the requested
  phase plus the wait after it) would fit a restore that never landed,
  but that is inference only.
- Flake in the shared test (3 of 21 at the bot: the 1.6 s brief return
  measured 1.5 and 2.1 s, the 7 m takeoff read 8.07 m): DEFERRED as a
  #33585 follow-up. Both checks (`arducopter.py` brief-return window and
  `assert_rangefinder_between(5.8, 7.9)` in the carry-over leg) are owned
  by `7f5f8ffe85`, #33585's test commit, which must not move. Shape of
  the follow-up: wrap each brief-return case, and the carry-over
  takeoff, in a bounded retry on the precondition instead of raising,
  windows unchanged. Not seen in this round's runs (the windows read
  0.4-0.5, 0.5-0.6, 1.7-1.9 and 1.5-1.6 s).
- Horizontal position reset leaves `gndKnownNE`: documented, not
  carried, by the user's decision (edge cases, more EKF state).
  `e68fe021f8` adds one comment line at the 10 x bound
  (`AP_NavEKF3_Control.cpp`), a new commit because the bound and the
  declaration are #33585's (`0b7027979e`). Listed as a known limit in the
  description draft. Derived from the source, not measured: none of the
  horizontal resets moves it (`ResetPosition()` at
  `AP_NavEKF3_PosVelFusion.cpp:116-149`, `ResetPositionNE()` from
  `setLatLng()`, the GPS reset and the external nav reset), only the
  origin move does (`AP_NavEKF3_core.cpp:2299`); it is refreshed every
  frame while the range finder measures the ground and while the terrain
  anchor drives the state, so the limit bites only in the flat-ground
  fallback above the range. The bot's numbers (300 m external position
  estimate at 21 m cleared relative position; 100 m kept it; carried
  through `ResetPositionNE`, 300 m kept it) are the bot's, not re-run.
- Stale description: RESOLVED in the draft (scratchpad
  `desc/34380.md`): five commits, when the cap is lifted (latest fused
  reading at 0.7 x max and under 5 s old, or the fallback engaged; the
  1.5 m raise within 0.5 s of a fusion), AC_Avoid acting only against a
  climb demand, the return-timing commit, the band, and the position
  reset limit. Not posted.

Measured (SITL, tier 2, 2026-10-13, debug SITL build: the worktree has
been configured `--debug` since the 2026-10-12 Replay run). Gate leg,
`obstacle / lower readings / held against them / height above ground
after`:

| build | runs | obstacle | lower | held (XKF5 rows) | after | result |
|---|---|---|---|---|---|---|
| fix branch | 5 + 1 | 0.3 s | 3.7 s | 0.3-0.4 s (4-5) | 7.3 m | pass |
| fix branch, attempt 1 forced to miss | 1 | 0.1 / 0.6 s | 3.7 / 3.7 s | 0.4 / 0.2 s (5 / 3) | 7.3 m | re-flown, pass |
| `4c3f1a7724` library reverted | 1 | 0.5 s | 3.7 s | 3.7 s (38) | 1.8 m | fails "held ... for 3.7 s" |
| reverted, lower 10 s, length check off | 1 | 0.2 s | 10.1 s | 4.9 s (50) | 7.3 m | fails "held ... for 4.9 s" |

The last row is the bot's control case: height above ground ends at
7.3 m, which the old leg accepted, and the hold check fails it. The
break-the-fix rows skipped the other legs by a temporary edit.

Full-test runs at the fix tip: EK3_OptflowAboveRangefinder 5 passes in
6 runs. Run 5 died on "Did not get SYSTEM_TIME message after 60 s"
inside a delay in #33585's second brief-return case, the host-stall
shape in the autotest playbook; the next test run wiped its logs, so the
.BIN check was not done; rerun passed. In the passing runs: brief
returns 0.4-0.5, 0.5-0.6, 1.7-1.9, 1.5-1.6 s, height above ground after
20.9-21.1 m; bound dropped at 211-213 m at 21.0 m up. Also passing:
FlowCeilingShortRangeFinder (25 m reach: highest 27.1 m, lost at
27.1 m; 27.5 m reach full stick: highest 28.4 m, kept; centred: held
28.5-28.6 m, lost at 28.6 m), FlowCeilingBacksDownIntoRange (back at
16.7 m), MaxAltFenceAvoid, MinAltFenceAvoid. flake8 clean; pr_review
checks clean apart from the two autosquash markers.

Not run this round: OpticalFlowLimits, Replay and the other flow tests
(the only non-test change is a comment; last passed at `7aa5017103` on
2026-10-12), the autosquash itself (rebase is not granted to this
session), hardware.

Pushed 2026-10-14: `7aa5017103` -> `d1f9ef8d72` (force): the test leg fixes folded into #34380's own test commit (`801b551d56`, test only), the position-reset known-limit comment as its own commit `d1f9ef8d72`. #33585's commits and `4c3f1a7724` unchanged. Mechanical gate clean. Replies and description not posted yet.

PR description updated and reply to the third AP-Review round posted 2026-10-14 (issue comment 6153655195).

## 2026-10-14: AP-Review round at d1f9ef8d72, no change

Both points from the last round closed (the rejected-readings leg fails
3 of 3 with 4c3f1a7724 reverted). The blocker is the short-reach band kept
on 2026-10-06 and put to a maintainer on 2026-10-07; the bot holds it open
until one answers, and nothing new is asked. The test failing on a host
with 40 CPU burners (6 of 10) is in lines shared with #33585 and stays with
its follow-up. Its description complaints were written before the
2026-10-13 description update.

## 2026-11-04: restacked locally on #33585's split and restructure

#33585's datum carry was split onto its own branch and its anchored flow
height moved into FuseOptFlow() after rmackay9's dev call review (see
`../33585/README.md`, 2026-11-04). This PR's five commits cherry-picked
clean onto `r1104/33585-restructure` as `r1104/34380`
(`1812f5690f`..`12b1f83aee`); their own +/- lines are identical to
`6dcb4f2b2d..9bb072fa82`, two context lines differ. Its added code reads
no terrainState. FlowCeilingBacksDownIntoRange, FlowCeilingShortRangeFinder,
EK3_OptflowAboveRangefinder, EK3_OptflowAnchoredTerrain, OpticalFlowLimits,
MaxAltFenceAvoid and MinAltFenceAvoid pass on it and on `9bb072fa82`'s
EKF. Local only; /pr-review owed before a push.

## 2026-11-04 (later): the brief-return timing fix moved to #33585

By Andy's decision after the /pr-review of #33585's restructure, this
PR's `1f4a368d3a` "time a flat-ground return on fused range readings" and
its test `9ca2cb6cc5` "cover range readings the terrain gate rejects" move
down to #33585, whose brief-return restore rmackay9 is reviewing (now
`f29e662721` and `0e864d3a57` on `r1104/33585-fix`). This PR keeps three
commits, restacked as `r1104/34380-3` on `r1104/33585-fix`: `28f1aff009`,
`7692f3b5eb`, `017069f29f`. `git range-diff` against `r1104/34380-2`
shows all three `=`. The 2026-10-12 record above stays where it is; the
fix it describes now ships with #33585.

Pass on `r1104/34380-3` (tier 2): FlowCeilingBacksDownIntoRange,
FlowCeilingShortRangeFinder, OpticalFlowLimits, MaxAltFenceAvoid,
MinAltFenceAvoid, EK3_OptflowAnchoredTerrain (hand-over leg 1.5 m),
EK3_OptflowAboveRangefinder. Mechanical gate clean against
`r1104/33585-fix`; check_branch_conventions.py passes. Local only.

2026-11-04 (late): restacked on #33585's folded branch as
`r1104/34380-final` (worktree `r1104-34380-final`): `45c85a8e58`,
`35ef362d6b`, `bf287bd7bd` on `r1104/33585-final` `94f37c4e0f`. `git
range-diff` against `r1104/34380-3` shows all three `=`. Copter builds;
FlowCeilingBacksDownIntoRange, FlowCeilingShortRangeFinder,
OpticalFlowLimits, MaxAltFenceAvoid, MinAltFenceAvoid,
EK3_OptflowAnchoredTerrain and EK3_OptflowAboveRangefinder pass once
(tier 2). Gate clean against `r1104/33585-final`;
check_branch_conventions.py passes. Not pushed.

## 2026-11-04: pushed on the reworked #33585

Force-pushed `9bb072fa82` -> `8ccc90891e`: three commits, unchanged in the range-diff, on #33585's `79800dbe59`. The brief-return timing fix and its test moved down to #33585. Description edits drafted, not yet posted.

Description edited 2026-11-04: the obstacle paragraph, test sentence and return-timing paragraph removed (now #33585's), the stack line says three commits on #33585, which stacks on #35014.

## 2026-11-04 (night): AP-Review at `8ccc90891e`; the should-fix fixed in #33585

AP-Review, REQUEST CHANGES
(https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-6635359077).
The blocking item is the short-reach band, still open and waiting on a
maintainer; unchanged. The should-fix (ending the anchor on a switch to
range finder height wrote the anchored ground in after the height reset
had used the old one) and the minor on EK3_OptflowAboveRangefinder's band
checks are both #33585's, and are fixed there (`../33585/README.md`, the
night of 2026-11-04): `131e45c62b` with EK3_OptflowAnchorToRangeHeight
(-8.8 m to -0.3 m), and the retries in `f28d923b5a`.

Restacked on `r1104/33585-r4` (`af48119e41`) as `r1104/34380-r4`, not
pushed: `17e88e01c2`, `a166a0e156`, `8d2f99b69e`. Range-diff against
`8ccc90891e`: the last two `=`; `17e88e01c2` has the same +/- lines and
differs only in context, where #35014's fix makes the tail of
getHeightControlLimit() subtract `flowTerrainState()` for every height
source. r4 replaces `r1104/34380-r3` (`c6d43b6f50`, the same tree), which
was rebuilt only because the base commits below it were reworded.

Tests at r3 `c6d43b6f50` (tree identical to r4), tier 2:
FlowCeilingBacksDownIntoRange, FlowCeilingShortRangeFinder,
OpticalFlowLimits, MaxAltFenceAvoid, MinAltFenceAvoid,
EK3_OptflowAnchoredTerrain (rise 8.1 m, worst 0.3 m, speed 1.011, TOfs
spread 0.03 m, 1.4 m after the anchor ends), EK3_OptflowAboveRangefinder,
EK3_FlowHeightLimitAfterRangeFallback (13.1 m) and
EK3_OptflowAnchorToRangeHeight (-0.3 m): all 9 pass once. Copter SITL
builds. Mechanical gate clean against `r1104/33585-r4`;
check_branch_conventions.py passes.

## 2026-11-05: restacked on #33585's folded branch (`r1104/34380-r5`, not pushed)

#33585's two review fixes were folded into the commits they fix
(`r1104/33585-r5`, tree identical to r4), so this PR's three commits were
cherry-picked onto it: `8f4def62f8`, `9bfae9b6d9`, `c2ac997b2f`, all `=`
in the range-diff, tree identical to `r1104/34380-r4`. Push this, not r4,
or the stack would carry #33585's unfolded commits.

Pushed 2026-11-05 (force, `8ccc90891e...c2ac997b2f` on
`pr-avoid-flow-ceiling-backup`), r5 on #33585's r5. Reply posted:
https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-6654940477

## 2026-11-10: 87 s above the cap on a customer quad (tier 1)

Beta `7b00f3b5`, flow-only (no GPS), 15 m range finder: log16
(1245450/44) spent 86.6 s above master's 9.5 m flow height cap (0.7 x 15 -
1), peak 17.3 m, in LOITER throughout, with aiding held (see #33585's
record, same date, for the height above the range finder).

## 2026-11-13: restacked, the limit under range finder height, pushed `d9116efc7c`

#35014 (`547d40894c`) and #33585 (`7b5453dd35`) were reworked and pushed
on 2026-11-13 (their records). This PR's three commits restacked onto
#33585's new head with no conflicts, all `=` in the range-diff:
`8f4def62f8` `dc6a629fc8`, `9bfae9b6d9` `0e3a44849a`, `c2ac997b2f`
`545caa41e9`.

On the restack FlowCeilingBacksDownIntoRange failed. It shrank the range
finder to 20 m at 25 m with range finder height, on the premise that the
EKF cannot navigate above the range there; #33585 now carries flow
navigation on above the range with range finder height too, so its
fallback engaged and relative position was never lost. The limit's
exclusion of range finder height was then a gap: with avoidance on,
AC_Avoid stopped a range finder height vehicle at the limit, below its
reach, so #33585's fallback could not be reached.

Two commits on top, unflown:

- `a0b75ff45c` AP_NavEKF3: lift the flow height limit under range finder
  height too. Raised and lifted as under any other height source, with a
  range height that passed its innovation check (`lastHgtPassTime_ms`)
  standing in for the terrain estimator's fusion, which range finder
  height skips. With EK3_RNG_USE_HGT's range height (active, not the
  configured source) the limit stays, as neither measures the ground.
- `d9116efc7c` autotest: FlowCeilingClimbsOutOnRangeHeight, and three
  tests retargeted that relied on range finder height keeping the limit:
  FlowCeilingBacksDownIntoRange to a 2 m range finder, too short for the
  fallback; EK3_OptflowAboveRangefinder's terrain-data leg loses the
  range finder at 3 m, short of the raise; EK3_FlowHeightLimitAfterRange-
  Fallback has the climb carry on past the limit.

Measured, tier 2, SITL at `d9116efc7c`: 12 flow, range height and datum
tests pass, MaxAltFenceAvoid, MinAltFenceAvoid, OpticalFlowLimits and
FlowCeilingShortRangeFinder among them (back at 0.5 m; climbs to 15.2 m;
the fallback test to 76.5 m). Fix removed: with the lift kept off range
finder height the climb is held at 4.7 m and the fallback test stops at
13.1 m; with no limit published FlowCeilingBacksDownIntoRange never gets
relative position back; with #35014's terrain state subtraction reverted
the fallback test stops at 7.2 m; with terrain data lifting the limit
without bit 2 the terrain-data leg climbs to 12.2 m.

Quick review, one Codex cold read. Rejected: that the terrain-data leg
could pass with no limit published, as flow navigation would leave
relative aiding once the range finder is lost. With no limit published
in that leg (the terrain-lifting mutation) the climb reaches 12.2 m and
the leg fails. Gate and check_branch_conventions.py clean.

Pushed 2026-11-13, force `c2ac997b2f...d9116efc7c`. Description updated
the same day: the cap lifted under any height source, the range finder
included, five commits, the two flow ceiling tests' new numbers, and the
three retargeted tests. Still open: AP-Review's band item, waiting on a
maintainer.

## 2026-11-14: AP-Review at `d9116efc7c`; #34851 carried, restacked, pushed `18d69e5ccf`

AP-Review round 18 (REQUEST CHANGES, 2026-11-13 23:57).

Blocker 1, range finder height with a short reach: reproduced (tier 2,
SITL at `d9116efc7c`, FlowCeilingShortRangeFinder with a range finder
height leg, 27.5 m reach on RNGFND1_MAX 40, full stick): relative position
lost at 28.1 m. Under range finder height the ground offset went invalid
the moment the source dropped to baro, where under baro height it stays 5 s
after the last terrain update, long enough for AC_Avoid to back the
vehicle into reach. The bot's suggested stamp of `gndHgtValidTime_ms` was
#34851's first version and was rejected there (it drives the terrain
estimator's re-anchor and the switch hysteresis, and stamped before the
height gate), so this PR now carries #34851's two commits (`b81a468c4c`,
`2071732ebb`). With them the leg keeps relative position, 4 of 4 runs
(28.4-28.5 m).

#34851 on top of #33585 opened a gap: the 5 s hold delayed #33585's
flat-ground fallback, the only thing that keeps range finder height from
taking a return from something passed over, so after a climb out under
range finder height a return 4 s after the range was lost moved the EKF
height 7.4 m and ALT_HOLD flew the vehicle down 3.5 m (probe, tier 2);
without #34851, 0.05 m. `02ea1b667c` engages the fallback on the terrain
estimator's or range height's ground rather than `gndOffsetValid`, and
recomputes the hold in the undone-return restore: 0.09 m. The new leg in
EK3_OptflowAboveRangefinderRangeHeight sends the return from a message
hook 1.5 s after the vehicle passes the range (it landed 1.9-2.1 s after
the last good reading): 0.08-0.09 m with the change, 7.3 m with
`02ea1b667c`'s engagement reverted.

#34851's in-flight leg shrinks RNGFND1_MAX to 5 m under a vehicle at
10 m; on #33585 that reads as a climb out and the fallback held relative
position past 7 s. Its copy here shrinks to 2 m, under the 2.86 m below
which there is no fallback (`18d69e5ccf`). Two cold-read points on that
test belong to #34851 (its record).

Replay of the customer quad's log16 (tier 1b) through `d9116efc7c` and the
new code, as flown and with EK3_SRC1_POSZ 2: all 5730 XKF1 records
byte-identical in both. With range finder height forced the replayed core
holds relative position at touchdown to 289.7 s against 285.4 s, #34851's
hold as designed; as flown no difference.

Blocker 2, the short-reach band under baro height: unchanged, waiting on a
maintainer (issuecomment-6039251667).

Restacked on #33585's `9709e5fd42` (its 2026-11-14 record). Commits:
`e1a49b3d1a`, `b77ba72422`, `1a259397f1`, `b47b95ae4b`, `765a238e68` (the
five before, `=` in range-diff), then `b81a468c4c`, `2071732ebb`
(#34851), `02ea1b667c`, `18d69e5ccf`. Tests at the final tree, tier 2:
EK3_OptflowAboveRangefinderRangeHeight, FlowCeilingShortRangeFinder,
EK3_RngHgtFlowLandingKeepsPosition, EK3_OptflowAboveRangefinder,
FlowCeilingClimbsOutOnRangeHeight, FlowCeilingBacksDownIntoRange,
OpticalFlowLimits, EK3_RNG_USE_HGT, EK3_FlowHeightLimitAfterRangeFallback,
EK3_OptflowAnchorToRangeHeight and Replay pass, and the 21-test set
(those plus the fence, terrain and range finder tests) passed one restack
earlier on the same C++; copter and plane build. `/pr-review --quick`:
gate clean, Codex audit CLOSED on blocker 1 and OPEN on the band. Pushed
2026-11-14, force `d9116efc7c...18d69e5ccf`. Unflown.

Reply posted 2026-11-14: https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-6876422082. Description updated the same day: the stack line names #34851's two commits, and a paragraph under Description gives the range finder height case and the fallback engagement.

## 2026-11-14 (later): AP-Review at `18d69e5ccf`; the band pinned under range finder height, restacked on #33585's `2a676c10d3`

AP-Review round 19 (REQUEST CHANGES, 12:16): blocker 1 at full stick
under range finder height confirmed fixed. Its blocker is now the
short-reach band, raised under range finder height as well with the
stick centred, and the range finder height leg flew only full stick.

Reproduced (tier 2, SITL, FlowCeilingShortRangeFinder with a fifth leg):
centred past a 27.5 m reach under range finder height, held 28.2-28.4 m
and relative position lost at 28.2 m; under baro height in the same run,
held 28.2-28.4 m and lost at 28.3 m. The same band by the same mechanism:
the raise lapses 0.5 s after the return goes, nothing brings the vehicle
back into reach with no climb demand, and the fallback needs 28 m.
`da37165080` adds the leg, asserting the hold and the loss as the baro
leg does, so a change that brings the vehicle back into reach has to
update both. The other legs in that run: 25 m reach lost at 27.1 m;
27.5 m at full stick kept relative position, highest 28.4 m on baro and
28.5 m on range finder height. The band still waits on a maintainer
(issuecomment-6039251667).

Restacked on #33585's `2a676c10d3` (its record): the ten commits `=` in
range-diff, the tree the previous head's plus #33585's two test commits
and the new leg. Commits: `86044e6fa1`, `fe2e4dda3c`, `d86877c611`,
`06e0c1f42e`, `2ec01d9234`, `8907b4f835` and `e0a924f3f8` (#34851),
`0dfccf17a6`, `cc00ed64e5`, `da37165080`. C++ unchanged since
`18d69e5ccf`. Tests at the head (tier 2): FlowCeilingShortRangeFinder
(five legs, on the same C++ one restack earlier),
EK3_OptflowAboveRangefinderRangeHeight and EK3_OptflowAboveRangefinder
pass. `/pr-review --quick`: gate clean (notes only), Codex cold read of
the new leg found nothing; audit: the band OPEN (deferred), the test gap
PARTIAL as the leg pins the loss rather than requiring recovery (as
intended), the stack note CLOSED.

The description's band paragraph names baro height only; a line for
range finder height is drafted.

Pushed 2026-11-14, force `18d69e5ccf...da37165080`. GitHub then showed
it conflicting with master: master's `c0a06ca560` adds
FenceTypeChangeTakesEffect where this PR's flow ceiling tests go (the old
head conflicts the same way). The stack, #35014 and #33585 included, was
replayed onto master `74f0f83f08` as `2b1e09671f`: one additive hunk,
both sides kept, the branch's patch otherwise identical. There,
FlowCeilingShortRangeFinder (the band numbers unchanged),
FlowCeilingBacksDownIntoRange, FlowCeilingClimbsOutOnRangeHeight,
OpticalFlowLimits, EK3_OptflowAboveRangefinder,
EK3_OptflowAboveRangefinderRangeHeight and FenceTypeChangeTakesEffect
pass (tier 2). Not pushed yet.

Pushed 2026-11-14 with #35014 and #33585 (their records), force
`da37165080...2b1e09671f`; the leg `da37165080` is now `2b1e09671f`. All
four of #35014, #33585, #34380 and #35147 mergeable after.

Reply posted 2026-11-14: https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-6879718705. Description updated the same day: the band holds under range finder height too, FlowCeilingShortRangeFinder pins it under both height sources, and ten commits after #33585's head.

## 2026-12-08: restacked on #33585's squash, pushed `decd568940`

#33585 folded its arming warning and that warning's test into earlier
commits (its record, 2026-12-08). This PR's ten commits were re-picked on
the new #33585 head unchanged: the tree is the old head's, `2b1e09671f`
is now `decd568940`, 37 commits to 35 with #33585's two gone. Pushed
2026-12-08, force `2b1e09671f...decd568940`, with the old head as the
lease; backup `pre-squash/34380-1208`.

In the same audit (SFD-O4 log115, 3408138/768, and the throw quad's
log21, 3408138/109, on the SFD beta at `f5dcbedb`): `e112f31ab8` replays
identically without it on both; `21da65de1d` did not run, as no flow lane
flew either vehicle, and Replay cannot see it: its revert leaves the
Replay binary unchanged, as on log114 (tier 1b). Both stay on top.

## 2026-12-09: Randy's removal measured, the limit kept only where it is needed, pushed `893ca338bc`

Taken to the 2026-12-09 dev call as the question of rmackay9's
2026-09-15 suggestion on #33585: once flow navigation carries on above
the range by default, remove `get_hgt_ctrl_limit()` and the vertical
avoidance outright. #33585 now does carry on by default, and the band
here had been waiting on a maintainer since 2026-10-07. Nothing was
written on GitHub after the call; Andy chose to measure the removal.

### The full removal (SITL, tier 2)

Built on the head `008d330b9c` with AC_Avoid's EKF limit source removed
(`4ed8f1ea5f`, its only consumer), against master `9eebb3a8b2` and the
head itself. Probe (scratch test, not committed): flow only, no GPS,
`RNGFND1_MAX` 40, ALT_HOLD takeoff to 5 m, 10 s in LOITER, 45 s full
climb, 20 s centred, LAND; each of baro and range finder height, with
and without an EKF origin, with the range finder reaching 40 m or only
25 m (`SIM_SONAR_GLITCH` from a SIM_STATE hook past the reach).

| range finder | master `9eebb3a8b2` | head `008d330b9c` | full removal |
|---|---|---|---|
| 40 m, reaching it | held 27.1-27.2 m, rel pos kept | 114.1-114.7 m, kept | 119.0-119.4 m, kept |
| 40 m, reaching 25 m, no origin | held 27.2-27.3 m, lost at 26.2-27.2 m | held 27.2 m, lost at 27.2 m | 119.2 m, lost at 37.7-38.1 m |
| 40 m, reaching 25 m, origin | lost at 26.3-27.2 m, failsafe LAND | lost at 27.1-27.2 m, failsafe LAND | lost at 37.9 m, failsafe LAND at 40 m |

Every row is the same under baro and range finder height. September's
blocker for the removal (range finder height, no origin, climbed to
169 m with relative position lost at 44 m) no longer occurs: the
flat-ground commits since keep it. Two of the four full-reach landings
failed to disarm on both the head and the removal (the touchdown
position step #34292 deals with; 0 of 4 on the final build).

#### Superseded 2026-12-09 (later) by sixteen landings

The two claims in brackets above are wrong. Eight landings each after
the same 45 s full-stick climb to about 120 m, baro and range finder
height with and without an origin, twice (SITL, tier 2, scratch probe
ScratchFlowHighLanding on a worktree at `893ca338bc`):

| build | disarmed | on the ground, not disarmed after 240 s |
|---|---|---|
| `893ca338bc` (copter `011f0c5b`) | 4 of 8, after 97 s | 4 of 8 |
| `893ca338bc` + #34292's `d553bea4b5` (copter `2ffb3078`) | 2 of 8 | 6 of 8 |

So #34292 as re-scoped onto #35077 does not cover the stuck landing,
and the 0 of 4 on the final build was a small sample. The claim rested
on the September analysis, which predates that re-scope. Master's
landings from its 27 m cap disarmed 8 of 8 in the probe above. The
description's paragraph was corrected the same evening. The sentences
above are left as written; the cause of the touchdown step is open.

Later the same evening the cause was found: flow fused within
centimetres of the ground at touchdown, which drags a position left
loosely coupled to the velocity by the long flow-only flight. With
FLOW_ALT_MIN at 0.15 m (ground clearance + 5 cm) or 0.3 m all eight
landings on `893ca338bc` disarmed. The floor that covered this went
from #34292 in its re-scope onto #35077; record and table in
`../34292/README.md`, "2026-12-09".

The full SFD set on the beta `c91baa2cd8` with the same AC_Avoid change
(`bc9e27cc67`, scratch branch): 166 of 170. Three were tests of the
limit itself (FlowCeilingBacksDownIntoRange, FlowCeilingShortRangeFinder,
EK3_OptflowAboveRangefinder's bit 2 leg), all passing on the unchanged
beta; EK3_FlowAxisLockoutRecovery timed out once and passed on rerun.

### Measured and rejected: removing the limit outright

A Codex cold read of the removal found the case that decided it. EKF3's
flat-ground fallback refuses a range finder whose maximum is under
2.86 m (`rngMaxAllowsFlatGround()`: under it the limit sits at its 1 m
floor and a climb out of range cannot be told from a failure), so
nothing navigates above such a range finder, and EKF2 has no navigation
above the range at all. Probe with `RNGFND1_MAX` 2 (SITL, tier 2):

| | master | full removal (`e66460a781`) |
|---|---|---|
| no origin | held 1.0 m, rel pos kept | climbed to 37 m, lost at 14.3 m, no failsafe |
| origin | held 1.0 m, rel pos kept | lost at 14.5 m, failsafe LAND from 16.6 m |

Short time-of-flight sensors on indoor flow copters with no origin are
the common case. Andy chose to keep the limit only where it is needed.

### The design pushed

`8907ceccf8`: EKF3 publishes no limit where `flowScaleHgtUsable()` and
`rngMaxAllowsFlatGround(RNGFND1_MAX)`, the fallback's own two tests.
Shorter range finders, no usable height source and EKF2 keep it, so
AC_Avoid and AHRS are unchanged. Kept from the old stack: `23496daf67`
(comment), #34851's two commits, `ae70565748` (flat ground engages as
range finder height ends) and its legs from `cca338d89f`. Dropped:
`5b3ccf3aed`, `58e497d350` (the lift and the band), `a9f1e4edb9`,
`6fa4fca3f0`, `008d330b9c` and FlowCeilingBacksDownIntoRange,
FlowCeilingShortRangeFinder, FlowCeilingClimbsOutOnRangeHeight (the
last duplicated by EK3_OptflowAboveRangefinderRangeHeight at default
avoidance).

Tests (`893ca338bc`): OpticalFlowLimits climbs past 51 m on EKF3 with
relative position held from the start of the climb and 10 s up there,
and keeps the 35 m cap on EKF2; OpticalFlowShortRangeFinderLimit holds a
2 m range finder at 1.0 m; EK3_OptflowAboveRangefinderRangeHeight flies
at default avoidance. The two tests of the limit move to a 2 m range
finder rather than go: the bit 2 leg (required within 0.5-1.6 m without
bit 2 and over 3 m with it, on true height, tiles loaded before arming) and
#35014's EK3_FlowHeightLimitAfterRangeFallback (baro displaced -8 m, so
a missing terrain state raises the ceiling; terrain state stepped
5.36 m, climb held at 1.0-1.1 m, required 0.6-1.6 m).

Each fails on the build it guards against (SITL, tier 2): on the full
removal the short range finder test (lost at 14.6-15.0 m), the bit 2 leg
(31.9 m) and #35014's test (75.7 m); without #35014's terrain state in
the limit (scratch variant) #35014's test (ceiling at 6.6 m); before the
change (`b24515834b`) OpticalFlowLimits (never past 51 m) and
EK3_OptflowAboveRangefinderRangeHeight (held at 4.5 m). At the head all
sixteen pass: the tests the stack adds or changes, MaxAltFenceAvoid,
MinAltFenceAvoid, OpticalFlow and Replay; on EKF2
(`--force-ahrs-type=2`) OpticalFlowLimits and the short range finder
test pass; copter, heli, plane, rover, sub, blimp, antennatracker and
Replay build.

Probe on the final build: 40 m reaching it 118.9-119.8 m, kept; reaching
25 m, lost at 37.6-38.1 m, failsafe LAND at 39.9-40.1 m with an origin;
`RNGFND1_MAX` 2 held at 1.0 m with and without an origin.

Full SFD set on the beta with this condition minus the height source
term (`3092e67d2d`, scratch): 167 of 170. FlowCeilingShortRangeFinder
and the old bit 2 leg are tests of the old design;
ThrowTossFlowLostHoldsPosition fails 2 of 5 on the unchanged beta too.
FlowCeilingBacksDownIntoRange and #33568's OpticalFlowFallbackHeightLimit
pass.

Codex cold reads, three rounds on the rework. Taken: the height source
term; the short range finder test needing real flight (`takeoff(0.7)`
returns at 0 m); OpticalFlowLimits checking relative position through
the hand-over; converting rather than deleting the two limit tests;
#35014's tolerance; tiles before arming. Accepted and in the
description: a range finder short of its configured maximum, travel
past 10 x height ending the fallback, a range finder as the only working
height source. Left for a separate fix: the hyperbolic analog range
finder clamps over-range readings to its maximum and reports them Good
(`AP_RangeFinder_analog.cpp`), and Copter's EKF failsafe returns without
an EKF origin (`ekf_check.cpp`).

Pushed `008d330b9c...893ca338bc` (force, lease pinned). Title "AP_NavEKF3:
drop the flow height limit where flow nav carries on above it",
description rewritten, comment to rmackay9 with the SFD Review header
(issuecomment-7560580434).

### AP-Review at `893ca338bc`: REQUEST CHANGES on the short reach

Blocking: a range finder whose reach falls short of 0.7 x `RNGFND1_MAX`
(27.5 m on 40 m: master holds 27.1 m in reach; here 117 m, lost at 37 m).
Its suggestion, the limit back once range data stops and the fallback
refuses, was not taken: the refusal comes 5 s after the return goes,
about 12 m past the reach at full stick, so AC_Avoid would back the
vehicle into range and the return would lift the limit again, a cycle
(derived from the timings and AC_Avoid's behaviour, not flown). A
per-flight latch was offered and not chosen. Answered as an accepted
trade-off (issuecomment-7563835310); waits on a maintainer.

## 2026-12-10: removing the limit everywhere, measured for rmackay9

rmackay9 is not in favour of keeping the EKF2 limit. Measured what
removing the limit everywhere costs, and whether short range finders can
keep flow navigation above their range without it. SITL, tier 2, on the
restacked head `6220b4de84` (copter `a7a0c1c0`) and two scratch builds
in `../pr-rebase-1210`: `scratch/nolimit-v1` drops AC_Avoid's EKF limit
source, its only consumer, so neither EKF limits the climb (`327dd09d`);
`scratch/nolimit-v2` also drops `rngMaxAllowsFlatGround()` from the
flat-ground engage test, leaving "last good reading at least 0.7 x the
maximum" (`cc71f8b3`). Probe `ScratchFlowCeilingProbe` (scratch, not
committed): flow only, no GPS, baro height, LOITER, full-stick climb,
20 s centred, LAND, with and without an EKF origin; the range finder
failure and short reach come from `SIM_SONAR_GLITCH` (full scale, out of
range high).

| case | head | limit removed | limit and gate removed |
|---|---|---|---|
| 2 m, 15 s climb | held 1.0 m, kept | 37 m; lost at 14.2-14.3 m; failsafe LAND at 16.6 m with origin, none without | 37 m, kept; drift 3.2-4.9 m over 20 s; disarms |
| 2 m, fails in a 1.0-1.3 m hover | lost 5.2 s after | - | lost 5.2 s after (fallback refuses) |
| 2 m, fails in a 1.7 m hover | cannot hover there | - | kept 27.6-27.8 s, 0.1 m drift over 20 s, lost during LAND; disarms |
| 2 m reaching 1.2 m, 15 s climb | held 1.0 m, kept | - | 37 m; lost at 13.6-13.8 m; LAND at 15.8 m with origin, none without |
| EKF3 40 m, 45 s climb | (112 m, kept) | - | 112 m, kept; drift 7.5-9.0 m over 20 s |
| EKF2 2 m, 15 s climb | held 1.0 m, kept | 37 m; lost at 14.6-14.7 m; LAND at 16.9 m with origin, none without | - |
| EKF2 40 m, 45 s climb | held 27.0 m, kept | 112 m; lost at 53.0 m; LAND at 55.3 m with origin, none without (drift 22.9 m over 20 s) | - |

Every landing disarmed. Conclusions: dropping EKF2's limit lets an EKF2
flow copter lose relative position about 13 m above its range finder's
reach (`gndOffsetValid` ends 5 s after the last range reading); the
gate exists only because the limit holds a short range finder at its
1 m floor, and without the limit the reading-near-maximum test handles
a 2 m range finder as it does a 40 m one, refusing a failure low down
and engaging on a climb out. What regresses is a range finder that
does not reach its configured maximum, the same class as the 40 m
reaching 25 m case the current design already accepts; and every loss
of relative position without an origin gets no failsafe.

First probe runs of the hover failure were void: `takeoff(0.8)` returns
at 0 m (its window is 0.55 +- 0.75 m) and the copter never left the
ground; rerun with an explicit ALT_HOLD climb to 1.0-1.35 m and 1.5-1.85 m.

## 2026-12-10 (later): the full removal, pushed `ebaea0fa7e`

Andy chose the full removal after the measurements above. Force-pushed
over `6220b4de84` (lease pinned). Now stacked on #33585 (with #35014),
#35614 v16 (`bad8eb3031`) and #35615 (`9d0932a4eb`), so the EKF failsafe
the description relies on runs without an origin. 43 commits; the PR's
own after #34851's two and the two ground commits:

| commit | what |
|---|---|
| `cd2b0552da` | AP_NavEKF3: the flat-ground fallback takes any range finder maximum; `rngMaxAllowsFlatGround()` gone; drift warning for every range finder under 11 m |
| `a7a8eaf2da` | autotest: the 2 m leg of EK3_OptflowAboveRangefinder now expects the fallback and the warning; EK3_RngHgtFlowLandingKeepsPosition's in-flight leg glitches the range finder at 40 m instead of cutting RNGFND1_MAX to 2 m, which relied on the gate |
| `5f54c09f1e` | AC_Avoidance: the EKF limit source gone from `adjust_velocity_z()` |
| `b74fbbd676` | autotest: OpticalFlowLimits past 51 m on EKF3, past 35 m on EKF2; new EK3_OptflowShortRangeFinderAboveRange (15 s climb, 10 s hold timed from centring, above 10 m, relative position throughout); bit 2 limit leg and EK3_FlowHeightLimitAfterRangeFallback removed; five dead AVOID_ENABLE 0 settings gone |
| `89c05c8256`, `202475752d`, `69ab019a4a` | AP_AHRS, AP_NavEKF2, AP_NavEKF3: the limit's interface removed; EK3_OPTIONS bit 2 no longer says it lifts the limit |
| `ebaea0fa7e` | AP_NavEKF3: `flowHgtLimit()` folded into `aboveFlowHgtLimit()`, its one caller; header comment corrected |

Checks (SITL, tier 2): every one of the 18 commits from #35614 up
builds; at `a7a8eaf2da` (limit still in place) EK3_OptflowAboveRangefinder,
EK3_RngHgtFlowLandingKeepsPosition and the old OpticalFlowLimits pass;
at the head 28 of 28 (the stack's tests, the Copter flow tests,
MaxAltFenceAvoid, MinAltFenceAvoid, BeaconPosition, Replay,
OpticalFlowFocusAlt, EKFFailsafeNoOrigin) and OpticalFlowLimits on
EKF2; every vehicle, Replay, single-precision Replay and AP_DAL_Standalone
build, and copter without range finder, flow or EKF2. The new test
fails on `6220b4de84` (held at 1.0 m) and with the gate kept (lost at
14.8 m); at the head it climbed to 41.2 m and held above 40.7 m.

Found along the way: OpticalFlowFocusAlt (#35614) failed every time in
this worktree, which holds SITL terrain tiles, on both the head and the
previous head; SIM_TERRAIN 0 fixes it (#35614 v16). The first rework
build failed EK3_RngHgtFlowLandingKeepsPosition 3 of 3 (0 of 3 before)
for the RNGFND1_MAX trick above.

Review (full): Claude per commit and Codex, then a Codex audit of every
finding. Taken: stack on #35615; tests right after each behaviour
commit; the gate commit's "changes nothing in flight" (false with
avoidance off or in STABILIZE) and the AC_Avoid commit's subject and
"about 5 s" corrected; the fold and its comments; EKF2 branch of
OpticalFlowLimits asserting the climb passes 35 m; the new test's name,
hold, timing and ending; a stale GUIDED comment. Stated residuals in the
description: with two downward range finders the reading and the
maximum can come from different sensors (#33585 already, for any pair);
a short range finder failing in the top 30% of its range engages the
fallback silently, and at the 1 m floor height never ends it; a range
finder under 1.4 m engages only above 1 m; the drift warning at each
arming under 11 m. Pre-existing, noted only: the hyperbolic analog
driver's clamp, flow scaling clamped at 1000 m, the fallback with flow in
a source set but EK3_FLOW_USE not navigation.

AP-Review's blocking finding at `6220b4de84` (short reach climbs with no
cap and no navigation) is answered by the removal's measured cost and
#35615 underneath; title, description and the reply posted 2026-12-10
(https://github.com/ArduPilot/ardupilot/pull/34380#issuecomment-7585463962). Its minor
(FLOW_ALT_MIN "ignored on the ground") is fixed in #35614 v16.
