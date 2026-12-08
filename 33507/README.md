# PR #33507 - estimate the accel-Z bias inside the AGL KF (EKF3)


Pushed 2026-11-24: `pr-agl-kf-zbias` `581ae5f429...79e11816d0` (forced, rebased onto master with #35105). Posted the same day: the reply to rmackay9 (https://github.com/ArduPilot/ardupilot/pull/33507#issuecomment-7131371380), replies in tridge's two threads and peterbarker's three (discussion_r4679921905, r4679922306, r4679922648, r4679923003, r4679923288), and the description edits (gate, flash, stack line, the new subtest, the rejected alternatives; "checks four things" became five).

## 2026-12-08: the onGround gate acted on the throw quad's log21; folded

The SFD beta at `f5dcbedb` (code `362ecfb687`) flew the throw quad's log21
(3408138/109): a GPS Loiter with `EK3_OPTIONS` 222, landed, armed for
10.8 s with the range finder at No Data, then disarmed. Replay with
`2b3d2c0145` (beta `7f5b248989`) reverted differs from 386.6 s, on the
ground after the disarm once the range finder read again: the AGL KF
height by up to 0.12 m and its velocity by 0.09 m/s, the main height by
1 mm (tier 1b). The gate, `!(onFloor || onGround)`, closed on `onGround`
there. Armed and landed reaches the same line through #35105; it did not
act on this flight, as the range finder read No Data. SFD-O4's log115
(3408138/768), a GPS acro, replays the same without it, as log114 did.

So the gate has flown, and it was folded into the bias estimate with its
two tests into the test commit: `38df56c770` + `2b3d2c0145` ->
`c21aaa2cb9`, moved back past the four build option commits, and
`221ccecf23` + `79e11816d0` + `b32ef70b3c` -> `87574b35fc`, whose floor
subtest figures are now the armed ones from `b32ef70b3c`. 25 commits to
22, the tree unchanged. Copter SITL builds at every commit whose code
changed, and OpticalFlowAGLKalmanFilter and OpticalFlowAGLKfFloorVelocity
pass at `87574b35fc` (tier 2). Pushed 2026-12-08, force
`8c12507850...2cef512e8d`, with the old head as the lease; backup
`pre-squash/33507-1208`. The SFD audit is in its `FLIGHT_VALIDATION.md`,
2026-12-08.

## 2026-11-25: rmackay9 asks to replace the floor hold with onGround. Measured: keep it

rmackay9 (review 2026-11-25, changes requested, "I'd like to test this a bit more"):
OptFlowFusion.cpp:886 "may need to be adjusted now that the vehicle code is telling
the EKF when it is landed", core.cpp:296 "I think we don't need this aglKfHeldOnFloor
any more. I think we should be able to simply use onGround". Reply posted
2026-11-25 with the plot, after the archive push that serves it:
https://github.com/ArduPilot/ardupilot/pull/33507#discussion_r4694585190,
and a pointer to it in the core.cpp thread (#discussion_r4694586405).

Since #35105, `onGround` while armed is Copter's `land_complete` (`detectFlight()`:
`motorsArmed && !dal.get_vehicle_landed()`); no other vehicle sets the flag. Copter holds
`land_complete` through a THROW carry until the throw is detected.

**Supersedes #34457's 2026-11-05 note** "the hold never engages on any of the 57
logs" (superseded in place there) on today's code. Replay of the 417 cached logs (375
distinct flights) through `b32ef70b3c` and the same build with the hold removed: the AGL
height differs on 16 flights, by 0.37 to 7.9 m. Every segment, on every replayed core,
is the vehicle on the ground, disarmed or landed, with the range finder reporting too
low; without the hold the height coasts up, with it it stays at the floor and closer to
the Good readings there are. The largest: 3.1 m over 41 s armed on the ground after a
landing (SFD-O4 refresh28 log51), 7.9 m disarmed (another airframe's setup
flight), and one
airframe that tipped over on landing with the main filter reading 0.6 to 1.8 m/s up for
14 s, the case the hold was written for (PR 0.10 m, no hold 3.2 m).

Replay of the landed flag: logs before #35105 carry none, so a Replay built with
`tools/floor_hold_onground/replay_landed_from_events.diff` (experiment only) takes it
from the log's own LAND_COMPLETE 18 / NOT_LANDED 28 / DISARMED 11 events. Determinism
checked: one build replayed twice gives identical output. Four logs with the AGL KF off
differ in velocity between builds (up to 25 m/s on one); both uses of the AGL KF check
the option, so that is a build artifact and not the hold. Not chased.

Variants, built on `b32ef70b3c` plus that change:

| variant | floor hold condition |
|---|---|
| A | this PR |
| R | `onGround` alone (rmackay9's suggestion) |
| B | `onGround` and the range finder reporting too low (fresh) |
| N | none |

Fleet scan (`landed_scan.py`): armed with `land_complete` set and the range finder
reading Good above its clearance + 0.5 m, 46 periods in 18 distinct logs, 417 s. 34 are
THROW carries, up to 39 s at up to 7.6 m. The non-THROW ones checked were bench handling
(upside down, pitched 82 deg at a wall) or a vehicle resting on something 1.1 to 2.3 m
up; none was flight.

Replay of the 26 throws with the AGL KF running (one throw quad, hand-launched,
~1 m carries; `compare.py`, `summarise.py`). Replayed A matches the flown AGL KF in the
carries within 0.13 m.

| | A (PR) | R (onGround) | B |
|---|---|---|---|
| AGL median through every carry | tracks the range in 7 (0.6-1.15 m) | 0.05 m in all 26 | 0.05 m in 3 of the 7 |
| carry flow innovation RMS, median | 1.29 rad/s | 5.99 | 2.35 |
| after release, AGL within 0.2 m + 20 % of range, median | 0.39 s | 1.14 s (later on 23 of 26) | 0.39 s (all 26 within 0.05 s of A) |
| flow innovation RMS first 3 s after release, median / max | 1.15 / 4.28 | 9.74 / 21.71 (over 2x A on 24) | 1.15 / 4.28 |

R's AGL height spikes off the floor whenever its gate accepts a reading, then the next
predict step pins it again (plot). SITL, the PR's six AGL tests: R fails
OpticalFlowAGLKfFloorVelocity (disarmed, range stepped up 3 m, AGL stays 0.10 m, which a
GCS sees as OPTICAL_FLOW.ground_distance); B passes all six.

Conclusion: the hold earns its place (16 flights), onGround alone would cover those
(each is disarmed or landed) but misfires through every THROW carry, and B is no better
than A (worse in 3 carries). Keep A. Plot: `plots/aglkf_floor_hold_onground_throw.png`
(throw-log19, the first carry, `tools/floor_hold_onground/plot_throw.py 3`).

Follow-up, asked whether THROW should stop reporting landed while carried (rmackay9
declined that on #35105 on 2026-11-16, for land_complete/EKF consistency). Same build,
`b32ef70b3c`, landed flag off (as flown) against on (from the events), 30 thrown
carries (`landed_onoff.py`): flow samples rejected in the 3 s after release, median 84 %
off and 35 % on; flow innovation RMS 2.07 against 1.43 rad/s. The stop/restart aiding
cycles around the throws in 5 of the 9 logs occur only with the flag off, and with it
off the EKF often reports the vehicle nearly still at release (0.1 to 2.7 m/s, against
2.5 to 6.3 with it on) and rejects all flow after. The in-flight yaw alignment completes
only with it off (5 logs), the trade rmackay9 accepted. No GPS in these logs, so this is
agreement with the flow sensor, not truth; the two builds' positions part by tens of
metres within 5 s. Conclusion: #35105's landed carry is the better behaviour for these
throws; no case to change THROW. It does not affect the floor hold question, which
compared A and R with the flag on in both.

## 2026-11-24 (evening): round 21's should-fix answered, pushed `b32ef70b3c`

`b32ef70b3c` (autotest) runs the two floor subtests armed in STABILIZE
with RC3 at 1300, once `EXTENDED_SYS_STATE` reports IN_AIR: land_complete
is clear and the vehicle still rests on the floor, so onGround is false
and only the floor test keeps the bias out, as on every lift-off for a
moment and a slow manual spool-up for longer. Each window is 15 s. The
log check requires NOT_LANDED as the last landed event before the window
and every range reading in it Good and at or below
`max(RNGFND1_GNDCLR, 0.05)`.

SITL, tier 2. The offset subtest's fault figures follow the first
subtest's collapse, as the bounds were relaxed to let both report:

| build | on the floor | with a 2 cm offset |
|---|---|---|
| as built (3 runs of 3) | 1.0004 | 1.0007 |
| `onFloor = false`, the gate on onGround alone | 0.069 | 0.018 |
| floor test on the corrected reading only | 0.12 | 0.018 |
| fused floor learns the bias | 0.90 | 0.90 |
| no gate | 0.029 | 0.018 |

A first version waited 3 s for the motors (NOT_LANDED came 1.2 s after
the throttle) and checked only the spread of the readings; the Codex cold
read asked for the floor bound and the Good status, both now in. Quick
review: gate clean, cold read of the final commit no findings, audit of
round 21's two items CLOSED. Description drafted: the sentence with
"0.030 without" carries these figures, and the stack line says "the last
nine". Pushed the same day; the description and the reply (issuecomment-7136265344)
posted 2026-11-24.

## 2026-11-24 (afternoon): AP-Review round 21 at `79e11816d0`, COMMENT

Should-fix: the first two floor subtests ("Bias variance holds while
resting on the floor" and the `RNGFND1_POS_Z` one) never arm, so
`onGround` closes the gate by itself and nothing tests `onFloor`.
AP-Review measured 1.0003 and 1.0006 with `onFloor = false`. Confirmed by
reading the test (tier 3): neither subtest arms. It asks for the floor
checks to run armed after land_complete clears, the lift-off window the
11-24 reply gives for keeping `onFloor` (bias std 1.0004 against 0.87 at
the first lift-off in the gate probe below). It also asks for the
0.042/0.030 and 0.024/0.019 figures in those comments, and the
description's "0.030 without", to be brought up to date: they were
measured before `onGround` joined the gate. Not changed. The
good-then-too-low lift-off hold stays a note.

## 2026-11-24 (evening): variant E committed, quick review, branches ready, not pushed

Local branches in `../fix-33507`, on master `d4d8a7d1e3`: `fc/34457-1124f`
(#34457, head `f3121b1ccb`) and `fc/33507-1124i` (this PR's eight on top,
head `79e11816d0`). They replace the `-1124c`/`-1124d` heads named below.

This PR's commits: `38df56c770` bias state, `221ccecf23` its test (both
unchanged), `121834863f` parameter and floor flag guarded, `f046e82fc5`
XKFA's log format guarded, `c98968f7c3` build_options.py: the AGL KF
option depends on RANGEFINDER, `8026353ffa` the AGL KF feature needs range
finder measurements (by default, and a range finder `#error` of its own
beside master's untouched optical flow one; the feature header includes
the range finder config), `2b3d2c0145` `learnBias = !(onFloor ||
onGround)` and `EK3_AGL_ABIAS_P`'s description, `79e11816d0` the armed
subtest. A single range-finder-only check was tried and dropped: forcing
the AGL KF on without optical flow then fails to link (undefined
AglKalmanFilter::InitialiseVariables, which lives in the flow-only block),
so master's flow check stays.

Quick /pr-review (gate, thread, Codex cold reads of every new commit, an
audit of the seven review comments). What it changed:
- The armed subtest as first written auto-disarmed at `DISARM_DELAY`'s
  10 s inside its 15 s window, and did not check the stimulus. Now
  `DISARM_DELAY` 0, asserts armed, and checks from the log that the
  readings sit above the floor; the offset went 0.06 -> 0.08 m because at
  0.06 only half did. Measured: 1.0009 over three runs, 0.0176 and 0.0177
  with the floor test alone.
- tridge asked for flow *and* range finder: the AGL KF define and its
  `#error` now need both, with the build option dependency to match (a
  Codex cold read of the first version flagged the missing `#error` and
  build_options.py entry). Forcing the AGL KF on with range finders off
  now stops at the `#error`.
- `rngOutOfRangeLowTime_ms`'s write guard matches its declaration
  (`2a7e1af8c6` in #34457). Overriding `EK3_FEATURE_RANGEFINDER_MEASUREMENTS`
  alone does not build on master either (storedRange), so not a supported
  configuration.
- FloorVelocity's return wait starts at 0.01 m, as OPTICAL_FLOW reports 0
  with no height above ground (`35fe76e1e8`).
- With E, FloorVelocity on this PR reads 0.000 m/s (three runs), the
  comment says so.
Disputed, not changed: E leaves QuadPlane VTOL, Rover and Sub learning
from an above-floor reading while armed (stated in the commit and the
comment).

Verified: SITL objects with flow and range finder identical to before
each guard apart from line numbers; feature-off SITL builds (no flow, no
AGL KF, no range finder) at both heads; Replay, AP_Periph; MatekF405
#34457 = master, this PR -84 bytes. The six AGL KF tests and OpticalFlow
pass at both heads.


## 2026-11-24: review round (tridge, peterbarker, rmackay9), rebased on master with #35105, not pushed

Local branches in `../fix-33507`: `fc/34457-1124c` (#34457, now 15
commits) and `fc/33507-1124d` (this PR's four on top), cherry-picked onto
master `d4d8a7d1e3`, which carries #35105. Before any fix both PRs' diffs
were byte-identical to the pushed heads (`e6d636fab3`, `581ae5f429`).

### rmackay9: is `onFloor` still needed now that #35105 sets onGround from land_complete? Kept.

SITL A/B on the rebased stack, tier 2. A throwaway probe arms in Loiter,
waits 10 s armed on the ground, climbs to 3 m, hovers 20 s, lands and
waits 15 s armed, three times. A is the gate as it is; B is
`learnBias = !onGround`.

| | A (`onFloor`) | B (`!onGround`) |
|---|---|---|
| bias std at the first lift-off, takeoff throttle 1800 | 1.0004 | 0.8719 |
| same, takeoff throttle 1650 | 1.0004 | 0.7310 |
| bias std at the later lift-offs and from touchdown to LAND_COMPLETE | 0.017-0.034 | the same |

The vehicle sits on the floor with onGround false for 0.32-0.45 s from
NOT_LANDED to the range leaving the floor, and 1.32-1.40 s from touchdown
to LAND_COMPLETE. After the first flight the std is already about 0.017
from learning in the air, so only the first lift-off differs.

Replay of three flights on SFD 4.7.3-beta3 (`b9b81e7703`, which carries
#35105; boots 754, 756, 759), tier 1b, as flown against B: identical on
two, under 0.009 in bias and bias std on the third. Those flights cannot
test this: the range finder reads out of range low on the ground
(`RNGFND1_MIN` 0.05, Stat 2 on every ground sample), so no reading reaches
either gate there. Their windows were shorter than SITL's: 0.16-0.26 s
from NOT_LANDED to lift-off, 1.25-1.81 s from touchdown to LAND_COMPLETE.

Inspection, tier 3: only `ArduCopter/land_detector.cpp` calls
`set_vehicle_landed()`. Plane sets fly-forward false in VTOL modes, Sub
always, and Rover is a ground vehicle, so all three take `detectFlight()`'s
non-fly-forward branch, where onGround is the disarmed state. Armed and
resting on the range finder's floor, B would learn from floor readings as
Copter did before #35105.

### Found while reworking FloorVelocity: a wrong bias freezes at the floor (open, tier 2)

With the bias state, a 3 m range step on the ground taken away after only
0.8 s, while the filter was still overshooting (3.55 m, +1.79 m/s), left
the bias at -0.376 m/s/s, its std at 2.119 and VAgl at -0.100 m/s, all
unchanged for more than 20 s at the floor. Every update there takes no
bias gain (range samples carry `onFloor`, and the fused floor passes
`learnBias` false), so the bias learned in the transient cannot be
unlearned, and the fused floor holds a standing velocity against it.
#34457 alone does not do this. Since #34457 fuses the floor rather than
clamping to it, a state below the floor gives an innovation that depends on
the bias, so "a reading at the floor carries nothing about the bias" holds
only while the bias is right. The 2026-11-06 entry measured the fused floor
learning the bias at 0.90 on the ground, against 0.030 with no gate. Not
changed: for discussion.

#### Later the same day: the fused floor learning the bias, A/B and Replay sweep. Rejected.

Variant C: the fused floor's `FuseAglKfHeight(..., true)`, range samples
at the floor still gated. A is the gate as it is.

SITL, tier 2: OpticalFlowAGLKalmanFilter's floor std 0.9012 (fails its
0.95 bound, as built to); first lift-off std 0.90 against 1.00 in the gate
probe. The frozen-bias provocation (3 m step dropped mid-overshoot, 40 s on
the floor) does not get better: A leaves the bias at -0.124 m/s/s, std
2.19, VAgl -0.033 m/s; C drives the bias to its +1.0 `EK3_ACC_BIAS_LIM`
limit with VAgl +0.46 m/s for the whole 40 s. Worst height error over the
range finder in the 18 s after the following lift-off: A -0.22 m, C
-0.15 m.

Replay sweep, tier 1b: beta3 Replay (`b9b81e7703`) as is against C, 177
logs from the replay cache that ran `EK3_OPTIONS` bit 3 with a range
finder (deduplicated; Replay deterministic, 12 of 12 identical A against
A). 132 carry XKFA in the build's format; the 45 without it give GPS only.
Height error is the AGL height against the tilt-corrected range finder;
GPS is horizontal velocity error to a 3D fix in flight.

| group | logs | lift-offs | bias std at lift-off p50, A / C | worst height error in 18 s after lift-off p50, p95, A / C | in-flight height error rms p50, A / C |
|---|---|---|---|---|---|
| flow quad, range finder too low on the ground, recent | 63 | 140 | 1.00 / 0.04 | 0.18, 4.14 / 0.24, 4.44 m | 0.12 / 0.12 m |
| same quad, older logs | 45 | 34 | 1.00 / 0.02 | 0.15, 4.40 / 0.22, 5.31 m | 0.21 / 0.49 m |
| 2.5 inch quad, MAVLink range finder | 40 | 103 | 0.02 / 0.02 | 0.28, 1.81 / 0.28, 1.84 m | 0.09 / 0.09 m |

Over all 354 lift-offs C is better by more than 0.1 m on 28 and worse on
48. GPS p95 on the flow quad's recent logs: median 1.09 -> 1.04 m/s.

Why: with the range finder too low on the ground the fused floor runs on
every filter step at the range finder's noise, far more information than
the floor holds, and collapses the std the gate exists to keep. The frozen
bias at the floor is left as is: the transient that teaches the wrong bias
also raises its std (2.1-2.2 here), so the filter relearns it in flight.

New, from the same sweep: on the 2.5 inch quad the gate does not hold the
std at all (0.02 at lift-off under A). Its `RNGFND1_GNDCLR` and
`RNGFND1_MIN` are 0.02 m, so `rngOnGnd` is the 0.05 m minimum, and its
on-ground readings run 0.02-0.09 m (the pre-arm median 0.02-0.06 m on six
logs). A median reading over 0.05 m is not on the floor, so the bias
learns on the ground. Candidate, not tested: `learnBias = !(onFloor ||
onGround)`, which #35105 makes cover an armed, landed Copter. Replay of
those logs (4.7.2, before #35105) reads the landed flag as 0, so it could
show only the disarmed part.

#### Variant E: `learnBias = !(onFloor || onGround)` for range samples, tested

The fused floor keeps `learnBias` false. A is the gate as it is.

SITL, tier 2, on the rebased stack (#35105 in), the gate probe:

| range finder on the ground | bias std at first lift-off, A | E |
|---|---|---|
| reads 0, under `rngOnGnd` | 1.000 | 1.000 |
| reads 0.04-0.08 m over a 0.05 m `rngOnGnd` (`RNGFND1_GNDCLR` 0.02, `SIM_SONAR_OFFSET` 0.06, `SIM_SONAR_RND` 0.02), like the 2.5 inch quad | 0.036 | 0.912 |

E holds 1.000 to NOT_LANDED and loses 0.09 in the spool-up, where neither
term holds; later lift-offs are the same under both. With the second
range finder and `SIM_ACC1_BIAS_Z` 0.5 set at the first takeoff, two runs
each: worst AGL height error over the range finder in the 18 s after
lift-off A -1.00 and -1.01 m (rms 0.43), E -0.41 and +0.39 m (rms 0.24 and
0.25); both learn about +0.30 by +18 s. The six AGL KF tests and
OpticalFlow pass on E (floor std 1.0003, offset 1.0006, injected bias
0.000 -> 0.340, FloorVelocity +0.0000 m/s). None of them catches the leak:
the floor subtest is disarmed with the reading on the floor.

Replay sweep, tier 1b, A against E over the same 177 logs: 97 identical.
Only the three beta3 flights carry #35105's landed flag, and their range
finder reads too low on the ground, so Replay exercises E's onGround only
while disarmed. First lift-off of each log and core with the bias std held
over 0.5: flow quad 106 -> 112 of 112, 2.5 inch quad 28 -> 31 of 37,
throw quad 8 -> 10 of 24, the rest unchanged. Worst height error in the 18
s after those lift-offs: better by more than 0.1 m on 4 (the flow quad's
log66 +0.39 -> +0.27 m; on the 2.5 inch quad +0.44 -> +0.32 and +3.16 ->
+2.89 m), worse on 2 (throw quad). All 354 lift-offs: 8 better, 5 worse by
more than 0.1 m. In-flight error changed by more than 0.1 m rms on four
log-cores: two better (3.19 -> 2.38, 0.55 -> 0.41 m) and a bench log's 2 s
hop worse (0.17 -> 0.78 m), where the range finder read 1.8-4.6 m against
a height near 1 m and A had learned +0.23 from a disarmed reading off the
floor. Landed dwells with the AGL velocity under -0.3 m/s: 2.5 inch quad 32
-> 29, throw quad 30 -> 32, flow quad 17 -> 17.

Cost: a vehicle handled or carried disarmed reads onGround, so its range
samples teach nothing until armed (the bench log; a throw quad carried
disarmed). A land detector false positive in flight stops the learning;
it does not fabricate anything. This is the idiom the EKF3 playbook gives
for an observability gate, `!onGround` beside the measurement test.

### tridge and peterbarker: flash on boards without the AGL KF

MatekF405 copter, which builds without optical flow, text bytes:

| build | text | against master |
|---|---|---|
| master `d4d8a7d1e3` | 864488 | |
| the stack as pushed, rebased | 864580 | +92 |
| #34457 with `d3d0e17ebe` | 864488 | 0, no symbol or string differs |
| this PR with `05169c0bfc` and `edc135e935` | 864404 | -84: a shorter log structure table and no XKFA strings |

The +92 was the parameter table entry (+16) and `AGL_ABIAS_P`,
`readRangeFinder()` (+56, the too-low time and the floor flag),
`InitialiseVariables()` (+8) and XKFA's longer format strings.

- `d3d0e17ebe` (#34457): `rngOutOfRangeLowTime_ms` only with the AGL KF.
- `05169c0bfc`: `EK3_AGL_ABIAS_P`, its member, and the range sample's
  floor flag and its writes only with the AGL KF. The first feature guard in
  NavEKF3's parameter tables; `AP_NavEKF3.h` now includes the feature
  header.
- `edc135e935`: XKFA's log structure entry only with the AGL KF, as
  AP_Beacon does for BCN.

SITL's EKF3 objects differ from before only in `__LINE__` immediates, and
its AP_Logger objects carry the same data. Built: MatekF405 at each,
SITL Replay, sitl_periph_universal AP_Periph. The two constants Peter
flagged, `rngFreshTime_ms` and `rngOnGndNoDataTime_ms`, are `static
constexpr` and cost nothing; they name literals that
`selectHeightForFusion()` uses outside any range finder guard.

### Tests at `fc/33507-1124d`

The six AGL KF tests and OpticalFlow pass. FloorVelocity, reworked in
#34457, reads -0.016 to -0.017 m/s with the bias state over three runs; the
old fixed waits read -0.006 to -0.038.


## 2026-11-05: restacked onto #34457's fused floor (pushed as `f11d194786`)

#34457 now fuses the floor below the AGL height as a measurement between range
samples instead of clearing the velocity on it (`1f0abd73bf`), through a
`FuseAglKfHeight()` helper (`88a32cdb07`), and names its limits (`1535dabf58`,
`5e4346a261`). Restacked onto `5e4346a261` on branch `r1105/33507-restack`
(worktree `r1105-33507`): `8745c38de2` (AP_NavEKF3), `f11d194786` (autotest).

- The conflict was the range update, which #34457 moved into the helper. The
  helper is now the 3-state Joseph update with a `learnBias` flag: the range
  path passes `!onFloor`, as the old inline `Kb = onFloor ? 0 : ...` did, and
  the fused floor passes false, since it is the same on-ground reading and
  carries nothing about the bias. With Kb 0 the update leaves the bias and
  `P[2][2]` alone and moves `P[0][2]`, `P[1][2]` by `(1-Kh)*Phb` and
  `-Kv*Phb`, the same as the prototype the SFD beta's Replay sweeps for
  #34457 ran, so #34457's Replay figures are this combination. The post-update `MAX(hgt, rngOnGnd)` goes, as on
  #34457; readers clamp.
- The bias test's comment no longer says the height is clamped on the ground.
- Commit messages: the bias commit says the fused floor takes no bias gain
  either; the test commit's floor velocity figures are replaced.

SITL at `f11d194786` (one lane, the worktree's own autotest.py): all five of
#34457's AGL KF tests, OpticalFlowAGLKalmanFilter, OpticalFlow and Replay
pass. OpticalFlowAGLKfFloorVelocity with the bias state and the fused floor:
-0.038, -0.006, -0.038 m/s over three runs (bound -0.1; -0.0001 on #34457
alone, -1.29 to -1.41 with no floor handling). Touchdown 0.10-0.16 m (bound
0.5), no coast below the minimum 0.003 m, after touchdown 0.31 m, hover hold
9.81 m; bias test: floor std 1.0003, with offset 1.0006, excursion
deviation 0.07 m, injected bias 0.000 -> 0.342. Copter builds with
`EK3_FEATURE_OPTFLOW_AGL_KF` 0; copter, plane and Replay build. Mechanical
gate and branch conventions clean; flake8 clean.

Evidence status: the bias state has flown on the beta on #34457's earlier
floor handling (clear at the floor); the fused floor with no bias gain has
SITL and Replay evidence only. The beta itself does not yet carry the fused
floor.

PR description updated 2026-11-05 for the restack: stack sentence (twelve commits ending at 5e4346a261; 8745c38de2 and f11d194786 this PR), flown-evidence line (bias state flown on the old floor handling; fused floor with no bias gain SITL and Replay only; floor velocity -0.006 to -0.038 m/s), injected bias 0.342, and the fused floor taking no bias gain.

## 2026-10-07: approved, rebased onto master and squashed (heads `ac92f50e6d`, on #34457 `c3204a1836`)

rishabsingh3003 APPROVED on 2026-10-07 and asked for the merge conflict
resolved and the commits squashed. #33507 is now four commits: #34457's two
(it is stacked on #34457) and its own two. Merging it takes #34457 with it;
the reply asks whether to merge #34457 first.

Squash map (old commit -> new), for review comments and CI runs that cite
the old SHAs: #34457's 764e4d4399, 5b814ea367, 2ae32c99ce, 55bd80a81b ->
`371a25c015` (AP_NavEKF3); 32d62e6685, f8651ffaeb, 69add987bc, 52c6ffbe30
-> `c3204a1836` (autotest). #33507's 7a14003440, 87ad9d25ca, 3c61823f21,
5f7b34a19f, 5ff859ed28, 342d104874 -> `decedef717` (AP_NavEKF3);
b578d499cc, 78cfc5979f, e4b58c2504, cedaf68d1e, 4e858b1068, 28b59bd51b ->
`ac92f50e6d` (autotest). Backups: `pre-squash/pr-aglkf-floor-velocity-20261007`
(55bd80a81b), `pre-squash/pr-agl-kf-zbias-20261007` (28b59bd51b).

Checks: squashed on the old base `e204ca77a8` the trees equal the old heads
exactly; after the rebase each PR's own +/- lines are identical to before.
The one conflict was `AP_NavEKF3.h`, where master had changed `_options` to
`AP_UInt32` on the line above `_aglKfAccelBiasPnse`; kept master's type.
`AGL_ABIAS_P` (var_info2 index 12) collides with nothing. At the new heads:
OpticalFlowAGLKfFloorVelocity and OpticalFlowAGLKfNoCoastBelowMin pass on
#34457 alone; those and OpticalFlowAGLKalmanFilter pass on #33507; copter,
plane and Replay build; copter and plane build with
EK3_FEATURE_OPTFLOW_AGL_KF 0. Both were flight tested at their pre-squash
heads (in the SFD beta through refresh10), so squashing is allowed.


### Superseded before pushing: #34457 kept as five commits

The two-commit shape above was never pushed. #34457's message described
three separate EKF fixes, so they stay separate commits, each followed by
its test, in the original order (the floor test needs the decay gate, which
is what exposes the latch): `42de1d07f1` floor velocity clear (764e4d4399),
`8e40047bf8` decay after a fusion gap (5b814ea367), `2622d00aba` floor test
(32d62e6685, its registration indent fixed in place), `d3df572550` coast
stop (2ae32c99ce + comment 55bd80a81b), `ec3c439aec` coast test
(f8651ffaeb + 69add987bc + 52c6ffbe30). #33507's own two follow:
`cc269a57cf` (AP_NavEKF3), `d48bf30698` (autotest). Final trees equal the
two-commit versions tested above; on the old base they equal the old heads.
Every commit builds and is flake8-clean, and the floor test passes at its
own commit. Heads: #34457 `ec3c439aec`, #33507 `d48bf30698`, force-pushed
2026-10-07; reply to the approval:
https://github.com/ArduPilot/ardupilot/pull/33507#issuecomment-6039192730

## 2026-10-02 restacked on #34457's coast stop (pushed as `5963bd0583`)

No change of its own in the second round; Codex's one finding against
`2df9bb8c06` was a single-commit read missing the offset subtest in the
next commit. Restacked on #34457 `18276345bf`; the only patch difference
is the neighbouring test name in the registration list. All three AGL KF
tests pass on the stack (floor 1.0003, with offset 1.0006, no coast
0.000 m). Description rewritten for the offset gate the same day.

## 2026-10-02 /pr-review of the offset gate: reworked (pushed as `e17f7e6379`)

Squashed and pushed 2026-10-02 as `e17f7e6379`, restacked on #34457's `7381308bf6` (force push; the eight earlier commits patch-identical). The PR description is not yet updated.

REQUEST CHANGES on `06dd0ef90e`, both must-fix rows from Codex cold
reads and confirmed in the source:

- The gate on the flag alone dropped the old test of the corrected
  height, which a tilted vehicle's slant reading reaches only after tilt
  correction. The gain is now zero on the flag or that test. SITL cannot
  rest a vehicle tilted, so not measured; it can only close the gate in
  more cases, and it is the test AP-Review already accepted.
- Master's on-ground substitute (`readRangeFinder()`'s `onGround` branch)
  never set the flag. It now does. Inspection only: an out-of-range-low
  reading reaches `continue` before that branch, so it runs only when good
  readings arrive without three fresh ones. A test built to reach it from
  boot (range finder below its minimum, disarmed) could not: the AGL KF was
  never valid there, with or without the fix, so it was dropped. That
  `continue` also explains why both master-based Replay arms held the bias
  std at 1.0 on the ground: nothing reached the AGL KF there.
- The subtest comment ("a millimetre or two on a level vehicle") now says
  what the correction moves: the sensor's vertical offset from the IMU in
  the earth frame.

All three AGL KF tests pass on the restacked branch (bias std on the
floor 1.0003, with the offset 1.0006).

## 2026-10-02: the floor gate tests the reading before the offset correction (since pushed, see above)

Branch `pr33507-port`: this PR's eight commits cherry-picked unchanged
onto #34457's new local head `45852b4417` (the diff against `4a6295de9b` is
exactly #34457's 77 added lines), then `06dd0ef90e` "AP_NavEKF3: gate the
AGL KF floor on the reading before offset correction" and `df974dddee`
"autotest: check the AGL KF floor gate with a range finder offset". Not
pushed; needs a `/prepare-for-push` grant for this branch and #34457's.

The gate from `876a8aa750` never closed in flight. On SFD-O4 log22
(`STAT_BOOTCNT` 553, the private analysis repo) a dataflash
probe in a Replay build showed the range measurement 0.15 mm above
`rngOnGnd` on every ground sample: the on-ground reading is lifted by the
position offset correction in `SelectVelPosFusion()` (`RNGFND1_POS_X`
-0.03, vehicle resting 0.5 deg nose-up), and the gate's exact comparison
fails. The bias std collapsed to 0.016 on the ground, as with no gate, and
a gentle takeoff sank the flow-only core 1.2 m. A first explanation (the
AGL height lifting off the floor) was refuted by Replay before this one;
and log25, resting nose-down, also collapsed on the old gate by a route not
identified. The fix flags the sample in `readRangeFinder()` when its
median reading is at or below `rngOnGnd`, before any correction, and zeroes
the bias gain on that flag alone.

Replay (cores 101, old gate against the fix): bias std at liftoff 0.016 ->
1.0 on log22 and 0.028 -> 1.0 on log25; flow lane height against the range
finder over the first 18 s, worst -1.38 -> +0.58 m on log22 and -0.68 ->
-0.30 m on log25. Flown on log24-30 (`caafe615` and later): bias std held at
1.0 on the ground at -1.8 to +11.7 deg of ground pitch.

The fixed arm on log22 sits up to 0.58 m above the range finder after the
climb, and log26 flew 0.5 to 0.7 m above it. log28 and log30 did not (within
0.25 m over five takeoffs). Whether that is an overshoot the bias now
learning from 1.0 causes, or terrain, is open; scoring against the GPS lane
does not settle it because the GPS lane lags 0.4 m in the same climbs.

`OpticalFlowAGLKalmanFilter` gains a subtest that sets `RNGFND1_POS_Z` 0.02
on the ground (SITL's simulated sensor position is `SIM_SONAR_POS`, so this
moves only the EKF's correction): bias std after 15 s 0.0189 with the gate
on the corrected reading, which fails the 0.03 bound, and 1.0006 with the
fix. The existing floor subtest now reads 1.0003 with the fix (0.0470 on
the old gate, as recorded); its comment carries all three numbers.

Figure: `plots/aglkf_floor_gate_offset.png`, from
`plots/make_floor_gate_plots.py`, which takes the four Replay BINs as
arguments.

## Restacked 2026-09-30 at `4a6295de9b`: stacked on #34457, P macro fixed

AP-Review 2026-09-30 (REQUEST CHANGES at `b8ee18a23e`) had two blockers, both
closed. Master now defines `#define P (const_cast<const Matrix24 &>(Pmut))` in
AP_NavEKF3_OptFlowFusion.cpp, so the cap helper's `ftype P[3][3]` failed to build
on every CI job; renamed `Pagl` in the commit that adds it. The floor velocity
wind-up the decay gate exposes is answered by moving the gate into #34457 behind
its floor clear; this PR is now the eight bias-state commits on top.

A self-review round (Claude only; Codex auth had expired) also: made
`aglKfCapVariance` restart a NaN variance at the cap with its row and column zeroed
(master's `MIN()` returned the cap, the `<=` test spread the NaN); fixed the doc
block (`u` and the prediction line), the "independent of" wording, the parameter
doc (floor gate, `EK3_ACC_BIAS_LIM`); moved the ASCII edits into the bias-state
commit; had the first test use `xkfa_recent_mean('Bias')`; and rewrote the floor
gate commit around the numbers with #34457 underneath (-1.00 -> +0.28 m worst gap,
0.083 -> 0.037 m RMS). Floor bias std with the velocity clear underneath is 0.0470
(this session, matching the record's three runs), not the 0.1201 measured without
it.

Measured at `4a6295de9b`: every commit builds on master, feature-off build OK;
excursion peak 90.1 m, height deviation 0.04 m, bias back to 0.000; injected bias
0.000 -> 0.345; floor std 0.0470; floor velocity -0.0011.

Analysis archive for [ArduPilot/ardupilot#33507](https://github.com/ArduPilot/ardupilot/pull/33507).
Branch `pr-agl-kf-zbias` (andyp1per fork), base `master`, head `0c429893cf`
(2026-07-27). Evidence is Replay on, and flights of, a 4-inch optical-flow quad
(MatekH743, ARK Flow, downward rangefinder), flights of a 5-inch baro-only
indoor quad, and Replay on a second flow-navigation airframe; numbers inline,
no logs committed.
Upstream logs the AGL KF as `XKFA`; the flights were on the SmallFastDrone
branch where it is `XKF6`.

## Status (one line)

The bias state is right; its process-noise default is not. Bias state
flight-validated; the decoupled process noise `EK3_AGL_ABIAS_P` (third
commit) was Replay-derived and then flight-confirmed, but the 0.05 default
that passes the autotest under-tracks thermal drift on two airframes
(0.1-0.3 flown; 0.3 flight-validated). The PR body and one code comment still
describe Qbias in terms of `EK3_ABIAS_P_NSE`, which the third commit replaced.

## Pushed 2026-09-29 at `b8ee18a23e`: the floor bias gate, and the test made to fail when it should

Nine commits on newer master (`b832113b10`), force-pushed over `45e7d66369`.
#34457 now stacks directly on this head rather than carrying copies.

- **New: `129d602eb6`**, zero the bias gain while the AGL KF height and its
  measurement both rest on the floor. tridge's "on-ground zero-innovation
  trap, unproven reachable" is reachable: on SFD-O4 log19 (see
  `../34457/README.md` section 6) the bias was fitted to a start-up transient
  2-5 s after boot and its std fell 0.20 -> 0.016 on the ground with nothing
  learned. Replay of log19 on its own firmware with the velocity clear of
  #34457 taken out, so this change alone: flow-lane worst height gap 4.63 ->
  1.43 m, RMS 2.34 -> 0.79 m, AGL KF level height error 0.61 -> 0.44 m; the
  ground wind-up is still there (-3.8 m/s) and the freed bias absorbs it,
  briefly at its +1.0 limit. That flight replays with XKFA, so the "flights
  cannot show the bias state" limit below no longer holds for it.
- **New: `b8ee18a23e`**, ground subtest: bias std after 15 s on the floor
  0.1201 with the gate, 0.0175 without, 0.047 with #34457 on top; bound 0.03.
- Excursion subtest: 3 s step, range finder must report the long readings
  (90.2 m), height within 1 m of its start through the excursion (0.06 m
  measured), height and bias back afterwards (0.06 m, 0.013). The helpers
  require every averaged sample valid and finite. Without the covariance
  cap change SITL dies with the floating point exception at 3 s too.
- The test disarms on the simulator's touchdown report instead of waiting
  for the land detector.
- Commit messages and comments corrected: commit 1's velD comment, "not
  anchored" (main-filter height is baro), and the thermal-drift justification
  for the default, replaced by what the 2026-09-10 A/B showed.

### Measured and rejected, 2026-09-29

| Change | Why not |
|---|---|
| Clear `SIM_ACC1_BIAS_Z` before landing, to stop the land detector timing out | Worse: 2 of 2 timed out. The main filter has learned about +0.5 of the injected bias by then, so clearing it makes the filter wrong the other way. |
| Blame the landing timeout on the floor gate | The failure is a flow-position step of about 1.3 m at the 0.47 m/s touchdown (else about 0.2 m), which leans the position controller on the ground and holds `LANDED` off; LDET shows only LARGE_ANGLE missing. Seen with the gate (2 of 5) and without it (1 of 3). Pre-existing; the step itself is not investigated. |
| Match `@Range` 0.01-0.5 to the code's 0..1 clamp | House practice: `EK3_ABIAS_P_NSE` documents 0.00001-0.02 against the same 0..1 clamp. |
| Fold the velocity decay into the covariance transition | The 2026-09-10 fix chose to gate the decay on a real dropout instead; the leftover mismatch is 0.5-5 s gaps only and would want its own A/B. |
| Re-open the bias variance at liftoff as well as gating | Byte-identical Replay output on logs 18-21: with the gate the std is already 0.233 at liftoff. |

## Review 2026-09-10: the bias state absorbs climb rate, and this record's evidence for 0.3 does not isolate it

The estimator algebra is sound - `F*P*F'` re-derived by hand term by term,
the Joseph update is exact for `H = [1,0,0]` and reduces to the 2-state form
when the bias terms vanish, symmetry is maintained on both triangles, and
`[H; HF; HF^2]` has rank 3 so the bias is observable in principle (third
order in dt, i.e. only from a height ramp over seconds). Simulated at Q=0.05
in a static hover with a true 0.3 m/s2 accel error, `b` converges to 0.2997
in 120 s with `BiasStd` 0.0084, in line with the flight numbers below. The
881-commit lag is clean: `merge-tree` conflict-free and
`AP_NavEKF3_OptFlowFusion.cpp` is byte-identical between base and master.

Three things block it, and the first two are about this record as much as
the PR.

**1. `aglKfB` absorbs any sustained AGL rate at `w/tau`.** The tau = 2 s
decay of `aglKfV` is gated on `!rangeDataToFuse`, which is a *per-sample*
flag, not "the rangefinder is absent". With a healthy 10 Hz rangefinder on a
400 Hz filter it is false on ~39 of 40 steps, so the decay runs continuously
in normal flight. To hold `aglKfV = w` against it, the prediction must be
driven by `b`, so `b` settles at `w/tau_eff`. Simulated on the shipped
equations with **true accel bias exactly zero**, a constant 0.9 m/s climb
drives `aglKfB` to +0.438 after 60 s at every Q from 0.05 to 0.30 - that is
`0.9/2.051` to three figures, a property of the propagation, not the gains.
Terrain does it too: 5 m/s over a 10% slope gives about -0.24 m/s2. The
failure this creates is the one already noted here as "the re-acquisition
transient after a long dropout": the 5 s timeout reset restores `h` and
zeroes `v` but deliberately *preserves* `b`, so a preserved +0.44 re-drives
`v` toward +0.9 m/s of spurious climb in a hover, with only `P[2][2] = 1.0`
to relearn it. That is a modelling defect, not a tuning question. Fix by
gating the decay on a real dropout, or by folding it into `F` so the
covariance matches what the states do - either changes the answer to "what
should the default be", so it has to be settled first.

**2. The under-tracking evidence does not isolate the bias state.** Running
this record's own metric - regress AGL-KF height change on true height
change over 1-5 s baselines - against the shipped filter with **no true
accel bias and no thermal drift at all** (hover, +/-1 m climbs, 0.04 m range
noise) reproduces the flight signature:

| EK3_AGL_ABIAS_P | slope 1 s | corr | slope 5 s | final b |
|---|---|---|---|---|
| 0.05 | 0.803 | 0.954 | 0.804 | -0.011 |
| 0.30 | 0.967 | 0.982 | 0.967 | -0.010 |

against the flown 0.59-0.71 at 0.05 and 0.83-0.94 at 0.3. `b` sits at -0.01
in both - there is nothing for it to track. The mechanism is that Qbias
propagates `P[0][2] -> P[0][1] -> P[0][0]`, so raising it raises the
*height* gain: converged hover `hStd` 0.124 -> 0.156 m and `Kh` 0.058 ->
0.084 across 0.05 -> 0.30, 45% harder pull toward the rangefinder. So "0.3
measures better" is real; "because 0.05 under-tracks thermal drift" is not
what that metric shows, and this record states it as settled. Discriminating
test: hold Q at 0.05 and lower `EK3_RNG_M_NSE` (or raise `EK3_ACC_P_NSE`)
until `Kh` matches the Q=0.3 case, then re-run the regression. If the slope
recovers, the parameter is a proxy for the height gain and the fix belongs
elsewhere.

For balance, the bias state does do its job on a genuine drift. True accel
error ramping 0 -> 0.35 m/s2 over 200 s in a hover:

| Q | 0.05 | 0.10 | 0.20 | 0.30 | 0.50 |
|---|---|---|---|---|---|
| bias lag (m/s2) | 0.052 | 0.032 | 0.021 | 0.017 | 0.013 |
| residual v (m/s) | -0.067 | -0.039 | -0.023 | -0.018 | -0.012 |

A higher default helps the thermal case too. The point is only that the
published evidence does not separate the two effects.

**3. Shipping 0.05 is not defensible as the diff stands.** The whole feature
is behind `EK3_OPTIONS` bit 3 and `EK3_OPTIONS` defaults to 0, so this
parameter cannot affect a vehicle that has not opted in - and the people who
opt in are the ones this record says 0.05 fails (1.3 m drift against 0.3 m,
0.2 recovering the full 60% PD-drift reduction on log66, log311 monotonic to
0.3). Nothing in the PR pins 0.05 either: its autotest requires only
`bias_after - bias_before >= 0.1` against a 0.7 m/s2 injection, 14%
tracking, which cannot distinguish 0.05 from 0.3. The overshoot constraint
cited here belongs to #33478 - neither `EK3_AglKfVelForVelD` nor
`_aglKfVelMaxSpd` exists in this tree. Either ship 0.2-0.3, or ship 0.05 and
say in the commit message and the parameter doc what was flown and what
holds the default lower.

### Corrections to the commit messages and comments

- `8373f1da1b` says "XKF6 now logs the bias estimate" - upstream it is
  **XKFA**. Downstream name leaked into an upstream commit message.
- The same commit says "only the inactive-lane and frozen hover corrections
  are removed before it". `git grep accelBiasHoverZ` on the base returns
  nothing: **the frozen hover-Z correction does not exist upstream.** This is
  exactly the failure the EKF3 playbook warns about.
- That sentence also understates what *is* removed. `learnInactiveBiases()`
  assigns `inactiveBias[active].accel_bias = stateStruct.accel_bias` on
  every IMU frame, so `velDotNED.z` already has the main filter's own
  accel-Z bias estimate removed. `aglKfB` is the **residual error in state
  15**, not an independent estimate - which contradicts "independent of the
  main filter" in the commit message and in two code comments.
- `@Units: m/s/s` is wrong. `Qbias = sq(P * imuDt)` with `aglKfB` in m/s2
  makes `P` m/s3, the same as `EK3_ABIAS_P_NSE`, which is documented
  `@Units: m/s/s/s`. Same error on the member comment.
- Parameter index 14 is downstream numbering (13 is `FLOW_QMIN` and 15 is
  `AGL_VD_SPD` on the fork). Upstream `var_info2` uses 2-11, so 12 is free
  and should be taken - as with #33478's index 15, the gap is invisible to a
  maintainer.
- Stale comments: the `EK3_OPTIONS` `@Description` for bit 3 still says
  "2-state" (this one reaches the wiki), as do three headers; the `Qbias`
  block still names `EK3_ABIAS_P_NSE`; ":790 so the hard reset finds v near
  zero" is no longer true given finding 1; and the observation model comment
  still reads `H = [1, 0]`.
- The parameter doc's "only updates from clean rangefinder measurements, so
  a higher value here cannot learn a bad bias" overstates it. The only
  cleanliness test is a 5-sigma innovation gate against the filter's own
  variance. Stale data cannot move it; *wrong* data - a slope, a reflective
  floor, something moving under the vehicle - moves it faster at higher Q.

### Robustness items

- **Covariance loses positive-definiteness ~0.7 s before the validity
  timeout.** The three diagonals are clamped (100, 100, 25) while
  `P[0][1]`, `P[0][2]`, `P[1][2]` grow unbounded. Simulated from the
  post-reset covariance with the rangefinder absent, `P00` caps at t = 4.0 s
  and the smallest eigenvalue goes negative at **t = 4.26 s**, while
  `aglKfValid` holds until 5 s. Inside that window `getHAGL()` and the flow
  range scaling still consume the filter and a returning sample would be
  fused through a non-PD `P`. From a converged hover the crossing is at 40 s,
  so the exposure is specifically reset-then-dropout - an intermittent
  rangefinder over grass or water. Pre-existing in the 2-state block, but
  this PR extends the clamp pattern rather than fixing it and adds two more
  unbounded off-diagonals. Clamp each off-diagonal to
  `sqrt(P[i][i]*P[j][j])`, or rescale the row and column when a diagonal
  clips.
- `Qbias` is unconstrained where the main filter uses
  `constrain_ftype(..., 0.0, 1.0)`. `@Range` is not enforced at runtime, so
  `EK3_AGL_ABIAS_P = 100` drives `P[2][2]` to its cap in about a second.
- `aglKfB` has no magnitude limit, where the main filter clamps to
  `EK3_ACC_BIAS_LIM`. With finding 1 that is what lets a climb push it to
  half a metre per second squared.
- `aglKfValid` is never cleared on persistent innovation rejection - the
  clear is only reachable inside the `!rangeDataToFuse` branch. A rangefinder
  that keeps delivering rejected readings never invalidates the filter; the
  5 s timeout instead hard-resets `h` to the rejected reading. The PR now
  carries `aglKfB` through that path unchanged, so a bias learned on bad data
  survives every reset for the rest of the flight.
- Two paths step `velDotNED.z` by the full learned bias with no notification
  to the AGL KF: `stateStruct.accel_bias.zero()` in `ConstrainVariances`
  when the delta-velocity bias covariance falls below the safe minimum, and
  the lane-switch copy in `AP_NavEKF3_Measurements.cpp`. After either,
  `aglKfB` is wrong by the whole step and relearns at Q - tens of seconds at
  0.05. This is what LupusTheCanine's "a shared AccZ bias?" is really asking
  about, and it deserves a sentence in the PR body.
- It is a closed loop, not one-way: `aglKfH` -> flow range scaling ->
  `FuseOptFlow` -> main filter velocity -> state 15 -> `velDotNED` ->
  `aglKfB`. Low gain, but the body should not call the AGL KF decoupled
  without qualifying it.
- `SelectFlowFusion()` returns early when `magFusePerformed && dtIMUavg <
  0.005f`, so `UpdateAglKf()` and its `h += v*dt` are dropped on roughly 10%
  of steps at 400 Hz despite the "every IMU step" comment. Modelled, it moved
  the slope by only a few percent - well below the decay effect - but it
  means the filter's internal clock runs slow, which a bias state absorbs.
  UNCONFIRMED as a contributor.
- `Qbias = sq(P * imuDt)` is loop-rate dependent, matching house convention
  (`Qvel` and the main filter do the same) - but it means "0.3 was
  flight-validated" is validated at one airframe's filter rate.

### Autotest

- The `>= 0.1` threshold on a 0.7 m/s2 injection accepts 14% tracking. The
  simulation converges the bias fully within 30 s in a hover even at Q=0.05,
  so the assertion could be `> 0.45` and would then constrain something.
- It tests a **step**; the parameter exists for a **ramp**. A subtest that
  ramps `SIM_ACC1_BIAS_Z` over ~120 s and checks tracking lag is the test
  that would distinguish 0.05 from 0.3, and is the one this record says is
  missing.
- Nothing asserts `XKFA.Valid` stays 1 after the injection, or that the
  vehicle stays inside rangefinder range while an instantaneous 7%-of-g step
  disturbs the main filter's altitude in LOITER.
- Two consecutive identical `land_and_disarm()` calls at the end. Harmless,
  but it reads as an unrun edit.
- The first commit ASCII-ises pre-existing `^2` and em-dash characters in
  comments it does not otherwise touch - out of scope under the surgical
  modification rule, and it missed one.

## Fixed and pushed 2026-09-10: head 0c429893cf -> 2532ac916e

One code change, the rest comments and messages.

- `@Units` was `m/s/s`; the state is m/s/s so its process noise is m/s/s/s,
  which is what `EK3_ABIAS_P_NSE` already declares. Fixed in the parameter
  doc and the member comment. `param_parse.py --vehicle ArduCopter` runs
  clean and emits `m/s/s/s`.
- Parameter index 14 (downstream numbering) moved to **12**, the first free
  index upstream. Verified no collision in `var_info2`.
- Code: `Qbias` now uses `constrain_ftype(..., 0.0f, 1.0f)`, mirroring what
  the main filter applies to `_accelBiasProcessNoise`. `@Range` is not
  enforced at runtime, so before this a value of 100 drove `P[2][2]` to its
  cap in about a second. Builds clean (`./waf copter`).
- The first commit message said XKF6 (the fork's name); upstream it is
  **XKFA**. It also claimed a "frozen hover correction" is removed before
  `velDotNED.z` - that does not exist on the base - and called the estimate
  "independent of the main filter". All three corrected: the message now
  says what the state actually is, the residual left after
  `learnInactiveBiases()` and `correctDeltaVelocity()` have removed the main
  filter's own estimate every IMU frame.
- Stale "2-state" wording fixed in four places, including the `EK3_OPTIONS`
  bit 3 `@Description`, which reaches the wiki. Fixed the pre-existing
  en-dash on that same line while editing it.
- `Qbias = sq(EK3_ABIAS_P_NSE * imuDt)` in the header block now names
  `EK3_AGL_ABIAS_P`; the observation model comment now reads `H = [1, 0, 0]`;
  the decay comment no longer claims the hard reset finds v near zero, since
  the bias state sustains `b_az*tau` against it.
- The parameter description no longer claims a higher value "cannot learn a
  bad bias". Stale or absent range data cannot drive it; a sloping or
  reflective surface can, and faster at higher values.
- Removed the duplicated `land_and_disarm()` in the autotest.
- The commit message now states that 0.1-0.3 was flown and 0.3
  flight-validated, and that the step-injection autotest does not pin the
  default.

Still open, and deliberately not changed: the **default remains 0.05**, and
the two design findings above (the decay gated on a per-sample flag, and the
fact that the under-tracking evidence does not isolate the bias state) need
measurement before either the default or the decay is touched.

## SITL A/B 2026-09-10: both review findings confirmed, and 0.3 is the wrong lever

Two runs on the PR's own tree (head 2532ac916e), Copter SITL, optical-flow
hover with an analog rangefinder, `EK3_OPTIONS=8`, single lane, and
**`SIM_ACC1_BIAS_Z = 0` throughout** - there is no true accel bias anywhere
in either test, so every non-zero bias estimate below is the defect.

### A/B 1: aglKfB tracks climb rate, not accel bias

Steady climbs and descents at both process-noise values, bias averaged over
the last 12 s of each phase, climb rate by least squares on `XKFA.HAgl`:

| Q | phase | w (m/s) | aglKfB | predicted w/tau_eff |
|---|---|---|---|---|
| 0.05 | hover | +0.000 | -0.007 | +0.000 |
| 0.05 | climb | +0.377 | **+0.155** | +0.184 |
| 0.05 | descent | -0.412 | **-0.155** | -0.201 |
| 0.30 | hover | +0.005 | -0.002 | +0.003 |
| 0.30 | climb | +0.375 | **+0.169** | +0.183 |
| 0.30 | descent | -0.407 | **-0.181** | -0.199 |

The sign follows the climb direction, the magnitude scales with the rate,
and it is essentially independent of Q - +0.155 against +0.169 for a 6x
change in process noise. Hover returns it to zero every time. The measured
values sit 8-23% below the `w/tau_eff` prediction, which is expected: the
rangefinder correction partially opposes the drift the decay creates, so
`w/tau` is an upper bound rather than an equality. **Finding 1 confirmed.**

### A/B 2: the under-tracking slope is a height-gain effect

Same airframe, oscillating height (+/- ~2 m bobs on a 8 s cycle, 12 cycles
per arm) so the filter's 1.8 s time constant shows as attenuation. An
earlier run using sustained ramps gave slope ~1.0 in every arm and settled
nothing - on a ramp a constant lag does not attenuate a change-vs-change
slope. The stimulus has to oscillate, which is what the flights did.

Regress AGL-KF height change on true height change (`SIM.Alt`):

| arm | EK3_AGL_ABIAS_P | EK3_RNG_M_NSE | slope 1 s | 2 s | 5 s | HAglStd | mean bias |
|---|---|---|---|---|---|---|---|
| A | 0.05 | 0.5 | 0.747 | 0.710 | 0.712 | 0.117 | +0.010 |
| B | 0.30 | 0.5 | 0.907 | 0.870 | 0.875 | 0.142 | -0.005 |
| C | **0.05** | 0.15 | **0.955** | **0.917** | **0.921** | **0.046** | -0.003 |

Arm A reproduces the flight signature this record used to justify 0.3
(measured 0.59-0.71 at 0.05); arm B reproduces the improvement (0.83-0.94 at
0.3). Arm C holds Q at 0.05 and raises the height gain directly by lowering
the rangefinder noise instead - and **beats arm B**, at 2.5x lower reported
height uncertainty.

So the slope responds to the height gain, not to the bias state. Note also
that arm B *inflates* `HAglStd` (0.117 -> 0.142) while improving the slope,
exactly as Qbias propagating through `P[0][2] -> P[0][1] -> P[0][0]`
predicts, whereas arm C improves the slope and tightens the variance. And
the mean bias is ~0 in all three arms, because there is no bias to learn.
**Finding 2 confirmed: EK3_AGL_ABIAS_P is acting as a proxy for the height
gain in this evidence.**

### What this decides

- **Do not raise the default to 0.3 on the strength of the under-tracking
  numbers.** That evidence does not isolate the bias state, and the same
  improvement is available without touching the bias process noise.
- Arm C is a **diagnostic, not a recommendation**: the SITL rangefinder is
  nearly noise-free, so `EK3_RNG_M_NSE = 0.15` is free here and would be
  over-trusting on a real sensor.
- The decay gate (finding 1) has to be fixed before any default is chosen,
  because it is what couples the bias state to vertical motion.
- What is **not** settled: whether a higher default is needed to track
  genuine thermal drift. That argument is separate and still standing - the
  bias-lag table above shows Q does help a real ramp - and it needs its own
  test with a non-zero `SIM_ACC1_BIAS_Z` ramp. These two runs say only that
  the *published* justification is the wrong one.

## Fixes 2026-09-10 (head b1e8ecbcd8): the decay gate, and the default stays 0.05

The decay defect is fixed by carrying **#33478's `b04875313b`** rather than a
new commit - the same defect, the same fix, and the same
`aglKfRngGapMax_ms` name. Note the two branches will not auto-dedupe: the
patch-ids differ because the surrounding line is `aglKfV += (aglKfB -
velDotNED.z)*imuDt` here and `aglKfV -= velDotNED.z*imuDt` there, so whichever
rebases onto the other needs a manual resolution or a skip. The clean
upstream answer is to split it into its own small PR that both depend on;
that is a call, not something done here.

Measured after the fix, same runs as before:

| | before | after |
|---|---|---|
| aglKfB, 0.38 m/s climb, Q=0.05 | +0.155 | **+0.0002** |
| aglKfB, 0.41 m/s descent, Q=0.05 | -0.155 | **-0.0001** |
| aglKfB, climb, Q=0.30 | +0.169 | **+0.0001** |

And it removes most of the under-tracking that the 0.3 default was argued
from - the three-arm run again, before and after:

| arm | slope 1 s before | after | HAglStd before | after |
|---|---|---|---|---|
| A Q=0.05 RNG=0.5 | 0.747 | **0.964** | 0.117 | 0.117 |
| B Q=0.30 RNG=0.5 | 0.907 | 1.086 | 0.142 | 0.141 |
| C Q=0.05 RNG=0.15 | 0.955 | 1.080 | 0.046 | 0.046 |

Q=0.05 after the fix (0.964) beats Q=0.30 before it (0.907), at the same
reported uncertainty, and B and C now overshoot slightly - a mild sign that
0.3 is too loose once the decay is gated properly. **So the default stays at
0.05**, and the flights that appeared to need 0.3 were compensating for the
decay, not for insufficient process noise. `OpticalFlowAGLKalmanFilter`
still passes: a real injected 0.7 m/s2 bias moves the estimate -0.013 ->
0.334.

Outstanding: the third commit's message still argues the default from the
flight values and should be rewritten around this result. That needs an
amend.

## Replay re-run 2026-09-10: blocked, and the sweep here is not reproducible upstream

The re-run this record owed cannot be done against the upstream branch.
Replaying log66 or log311 emits **no XKFA**, because Replay inherits the
input log's format table and these flights were recorded on the fork, where
the AGL KF is XKF6. The bias state is therefore unobservable in replay. Full
elimination of the other candidate causes is in `REPLAY_LOGS.md`; the short
version is that `--parm` does reach the replayed EKF (a control moved the
replayed core's `XKF4.SH` from 0.0777 to 0.0170), the feature is compiled
in, and `Log_Write_XKF5` runs for the replayed core in the same function.

**This means the process-noise sweep cited above was taken on the fork
build.** It is not reproducible from this record as written, and a
maintainer who tries will get nothing.

The one proxy available in the replay output is PD drift, which is the
metric this record uses for log66. It does not separate:

| arm | PD drift rate | total over the window |
|---|---|---|
| pre-fix, Q=0.05 | -0.0029 m/s | +0.111 m |
| pre-fix, Q=0.30 | -0.0000 m/s | +0.151 m |
| decay fixed, Q=0.05 | +0.0005 m/s | +0.182 m |
| decay fixed, Q=0.30 | -0.0029 m/s | +0.148 m |

All four are the same to within the spread, against a PD range of ~8.7 m
over the flight. Caveat before this is read as contradicting the "0.2
recovers the full 60% PD-drift reduction" finding: the replay ran with
`EK3_OPTIONS=8`, so the AGL KF only drives optical flow scaling, and its
influence on PD is indirect. It is also possible the original number was
measured over a different window. What can be said is that the reduction
does **not** reproduce with this metric on this configuration, so the
finding needs re-deriving rather than being cited again.

The SITL A/B above remains the evidence for the decay fix and the default.

## The problem

The 2-state AGL KF integrates `velDotNED.z`, which still carries the *error*
in the main filter's accel-Z bias estimate. Correcting an earlier claim here
and in the PR body: `correctDeltaVelocity` does remove the active lane's
estimate, because `learnInactiveBiases` assigns `stateStruct.accel_bias`
straight into `inactiveBias[i]` when `accel_index_active == i`
(`AP_NavEKF3_Measurements.cpp:1363-1365`). So the residual is the estimate's
error, not the raw sensor bias - which is what the commit message says and
what this record said wrongly. With no bias state the rangefinder only
partially corrects the drift, so the AGL height sits high by an amount that
tracks the main filter's bias: `HAgl - RFND*cosTilt` was +0.33 m at
`XKF2.AZ` 0.51 decaying to +0.13 at 0.21 (4-inch quad, log56). Not tilt
(which lowers it), not lag (it was high during the climb). That offset feeds
the flow velocity scaling (~20% early-flight scale error), would corrupt
altitude outright if the AGL height were fused as the rangefinder
observation (#33359), and with #33478 a short AGL velocity becomes a short
main-filter velocity and a sinking altitude hold.

## The conclusion and why

Add the bias as a third state, `[h, v, b_az]`, observable from successive
rangefinder updates, with the Joseph update reducing to the 2-state form when
the bias terms are zero. Flown on the 4-inch quad, log59 (not committed):
`Bias` converged to -0.065 (std 0.018) and `HAgl` tracked the rangefinder
with no offset.

Then it was too stiff. `Qbias` was sized for a static bias, but the bias
drifts with IMU temperature (~5 C of prop-wash cooling per flight). log66:
`BiasStd` locked at 0.009, a persistent +0.1 m/s upward residual in both
`VD` and `-VAgl` while the rangefinder was flat, and altitude ran to 1.16 m
against 0.13 m with the rangefinder selected as height source all flight.
The lever is the residual velocity, not the height switch.

Hence the third commit: a dedicated `EK3_AGL_ABIAS_P`, decoupled from the
main filter's `EK3_ABIAS_P_NSE`. It is safe to loosen because the AGL-KF bias
is a pure random walk with no prediction term - it changes only in the
innovation-gated rangefinder update, its covariance is capped, and after 5 s
without the rangefinder the filter is marked invalid - so a looser value
cannot learn a bad bias on stale range data, unlike the main filter.

## Key findings

### Replay sweep on log66 (PD drift over the hover / main-filter AZ std)

| setting                          | drift  | AZ std |
|----------------------------------|--------|--------|
| baseline (shared 0.02)           | 0.74 m | 0.034  |
| shared EK3_ABIAS_P_NSE = 0.1     | 0.29 m | 0.051  |
| decoupled EK3_AGL_ABIAS_P = 0.1  | 0.40 m | 0.034  |
| decoupled 0.2                    | 0.30 m | 0.033  |
| decoupled 0.3                    | 0.27 m | 0.033  |

Raising the shared noise recovers the drift but makes the main filter's bias
noisier (0.051), the bad-bias risk. The decoupled parameter recovers the full
~60% reduction at 0.2 with the main filter unchanged.

### Under-tracking at the default, fixed at 0.3

Regress AGL-KF height change on rangefinder height change over 1-5 s
baselines (slope 1.0 = perfect; the input normalises out so flights of
different aggression compare). Flown on the 5-inch baro-only quad (not
committed):

| log            | `AGL_ABIAS_P` | slope     | corr      |
|----------------|---------------|-----------|-----------|
| log35          | 0.05          | 0.70-0.71 | 0.93-0.94 |
| log38 phase 1  | 0.05          | 0.59-0.61 | 0.89-0.90 |
| log41 seg1     | 0.3           | 0.83-0.85 | 0.96      |
| log41 seg2     | 0.3           | 0.84-0.87 | 0.96-0.97 |
| log41 seg3     | 0.3           | 0.90-0.94 | 0.97-0.98 |

Low slope at high correlation is a gain error, not noise, which is what
made it findable. With 0.3 and #33478 that airframe held 36 s hands-off at
0.13 m true std.

The same value came out of a Replay sweep on a second flow-navigation
airframe (log311, not committed), metric = main-filter altitude lag behind
the rangefinder over a 0.9 m/s climb: 1.70 m at 0.05, 1.03 at 0.1, 0.47 at
0.2, 0.20 at 0.3, ~0 at 0.5, monotonic, with no hover-height penalty and no
jitter (0.026 m against the rangefinder's own 0.040). 0.3 rather than 0.5
keeps the re-acquisition transient after a long dropout proportionally
smaller. A third airframe wanted 0.1-0.2.

The intuitive reading is backwards: a rising `XKFA.Bias` during a climb
looks like the bias "stealing" velocity, which argues for a lower Q. The
Replay refuted it; the ramp is the filter correctly tracking the offset and
needs to be faster.

### The default is the autotest's number, not the airframe's

0.05 passes `EK3_AglKfVelForVelD` (a sudden bias step overshoots at >=0.1)
and gives ~36% of the reduction. Flown at 0.05 on the 4-inch quad (log67):
`BiasStd` locked at 0.0156, exactly as Replay predicted (~0.0155), and
altitude still drifted (1.3 m against 0.3 m) on a flight that cooled 7 C.
Replay predicts 0.2 gives `BiasStd` 0.041. A slow thermal drift and a step
are different tests; the default is tuned to the step. The parameter doc's
own argument ("only updates from clean rangefinder measurements, so a higher
value cannot learn a bad bias") supports a higher default.

### The bias freezes on a dropout, and the velocity does not go to zero

With no measurement `aglKfB` holds (by design) while the prediction keeps
adding `(aglKfB - velDotNED.z)*dt`; the 2 s decay leaves a steady state of
residual x tau, not zero. The bias state shrinks the residual but any
unlearned part still integrates. The consequence for consumers of `aglKfV`
and `aglKfH` (the velD fusion, the height-source switch in #33359, the HAGL
gate in #32472) is written up in `../33478/`.

### The root beneath it

The 4-inch airframe's accelerometer reads ~0.77 m/s^2 low at 45 C despite
`INS_TCAL1` enabled to 70 C (IMU.AccZ -9.04 at 45 C, -9.79 at 28 C, pre-arm,
level). The whole chain - ground bias learning, AGL-bias tracking, residual
velocity, altitude drift - is compensating for a sensor that should read
flat over temperature. Fixing the thermal calibration removes the thing being
chased; this PR makes the chase work in the meantime.

## What is here

```
33507/
  README.md    <- this file
```

No logs committed; logs 56, 59, 66 and 67 (4-inch quad), 35, 38 and 41
(5-inch quad) and 311 (second airframe) are cited by number only.

## Reproduce

```
git checkout pr-agl-kf-zbias
./waf configure --board sitl && ./waf copter
Tools/autotest/autotest.py --no-configure test.Copter.OpticalFlowAGLKalmanFilter
```

The Replay sweeps are real-log only (`--force-ekf3` over a log carrying
RISI/RFRN/RRNI/ROFH). The under-tracking has no SITL reproduction yet:
inject a slowly ramping `SIM_ACC1_BIAS_Z` during a flow hover with repeated
1-3 m climbs at 0.05 and 0.3, and regress `XKFA.HAgl` change on rangefinder
change; the default should show a slope well under 1 at high correlation.

## Branches and people

- `pr-agl-kf-zbias` - the PR branch (three commits: state, autotest,
  decoupled process noise).
- Author: @andyp1per. No maintainer review yet.
  - Superseded 2026-10-11: rishabsingh3003 APPROVED on 2026-10-07 and asked
    for the conflict resolved and the commits squashed (top of this file).
- Consumed by #33478 (`../33478/`), whose flight validation ran this filter
  at 0.3; #33359's `aglKfH` fusion needs it.
- Reviewer question (LupusTheCanine): a shared AccZ bias? The AGL KF bias
  has to stay learnable while the baro is gated, which is exactly when the
  main-filter bias freezes; #33478 makes the main bias observable through
  the velD fusion instead of by sharing the state.


## Covariance conditioning, and what the bias bound does not fix (2026-09-12)

rishabsingh3003's review asked for a limit on the bias state. The limit went
in as `EK3_ACC_BIAS_LIM`, but it is not what makes the filter safe, and the
measurement says so.

Scenario, both in SITL and in a standalone copy of `UpdateAglKf()`: hover at
a true 10 m AGL and hold the range finder 80 m long for 4 s, far enough out
that every reading fails the innovation gate, then restore it.

| build | outcome |
|---|---|
| PR as-is | SITL aborts, `ERROR: Floating point exception`, when good readings resume |
| + bias bound only | aborts at the same point |
| + bound + row/column variance cap | passes; AGL height 9.97 -> 10.02 m, peak abs bias 0.023 |

Mechanism: the caps clamped the diagonals only, so while the gate rejects,
`P[1][2]` gains `imuDt*P[2][2]` every step with `P[2][2]` pinned at its cap
and `P[0][1]`/`P[0][2]` integrate that in turn. The implied correlations pass
`sqrt(P[i][i]*P[j][j])` and the gains built from them are unbounded. In the
standalone copy `P[0][1]` reaches 690 against 98 with the cap applied as a
row/column scaling, and the peak bias 3.11 m/s/s against 0.21.

**Do not "fix" the gate-reject inflation to scale the whole matrix.** It is
the better arithmetic and it measures worse: it carries the correlations
across the rejection, so the first accepted reading after a glitch lands in
the bias state. On a 60 m false reading that takes the peak bias from 0.93 to
16.9 m/s/s. The diagonal-only inflation decorrelates, and that is what
protects the bias state. There is now a comment in the code saying so.

Two magnitudes in the 2026-09-12 dev-call review did not reproduce: it
reported a bias of 91.56 m/s/s and a height of 57.58 m where the standalone
copy tops out near 3.11 and 29.3 under the same scenario shape. The direction
of the finding held; the numbers did not.

`EK3_AGL_ABIAS_P`'s stated rationale did not survive measurement either. The
parameter description claimed it lets the bias track IMU temperature drift.
Stepping the true residual and measuring the response: 63% in 27.9 s at 0.01,
9.5 s at 0.05 (the default), 6.4 s at 0.1, 4.0 s at 0.3. Seconds, not a
thermal timescale, and a 6x change in the parameter buys 2.4x in the time
constant. Description reworded to say what it does.

Coverage: `OpticalFlowAGLKalmanFilter` now has a second subtest for the
excursion. It needs a lidar-class range finder (`RNGFND1_MAX` 100,
`RNGFND1_SCALING` and `SIM_SONAR_SCALE` 20) - at the default 40 m ceiling the
covariance inflation opens the gate wide enough to accept an in-range glitch
within about half a second, so the filter re-anchors instead of coasting and
the failure never arises.

## Tidy round (2026-10-03, local, not pushed)

Restacked onto the updated #34457 (cherry-picked, content identical apart
from the base's registration indent). New commits: its registration
re-indent, and the floor test comment updated for the bias state: without the
velocity clear -1.29 to -1.41 m/s over three runs (the bot saw -3.77 and
-1.391), about 0 with it. All three AGL KF tests pass. The push will be a
force push of the whole stack.

Pushed 2026-10-03: d971b694cb -> 28b59bd51b (force; 10 commits restacked with identical patch-ids, 2 new).
Reply posted 2026-10-03: https://github.com/ArduPilot/ardupilot/pull/33507#issuecomment-5973590672

## 2026-10-08: rebased onto #34457

Head d48bf30698 -> c34e097cc4: its own two commits (a14ef99f77, c34e097cc4) rebased onto #34457 7f83487786, patches unchanged apart from context lines. Copter builds; OpticalFlowAGLKalmanFilter and OpticalFlowAGLKfNoCoastAfterTouchdown pass.

## 2026-10-11: AP-Review round at c34e097cc4, and the restack onto #34457's fix

AP-Review REQUEST CHANGES at c34e097cc4. Its main finding is #34457's: the
floor hold's last reading was written for every range sample, before the
tilt return and the gate, so a rejected short reading at height armed the
hold and pinned a valid AGL height to the floor. RESOLVED in #34457's fix
branch (`fix/pr-aglkf-floor-velocity`, 0c76bb6a54 and test deaf5a44d2; see
34457/README.md 2026-10-11).

Restack: scratch branch `tmp/33507-restack` at the fix tip, then this PR's
own two commits cherry-picked (a14ef99f77 -> fbc2bfd285, c34e097cc4 ->
c2e5be9ccd). No conflicts: the fix's two new writes sit next to
`lastAglRngFuseTime_ms`, one line from this PR's `aglKfP[2][2]` additions.
Copter builds. All five AGL KF tests pass on it (SITL, no terrain tile):
OpticalFlowAGLKalmanFilter (bias std on the floor 1.0003, with the offset
1.0006; excursion peak deviation 0.06 m, bias -0.011 -> 0.000; learned
0.343), FloorVelocity (rise 3.32 m, HAgl 0.100, VAgl -0.0002),
NoCoastBelowMin (step 0.072 m/s, rise 0.000), NoCoastAfterTouchdown
(0.050-0.326 m, velD 2.73) and the new NoFloorHoldInHover (std 0.139 ->
0.462, 9.80 m). The height std grew x3.3 here against x2.3 on #34457 alone
for the same 0.2 s provocation, so the bias state leaves the hover test
less margin before the gate accepts the short reading; one run, not
characterised further.

CI failure at c34e097cc4 (tests1d, OpticalFlowAGLKfNoCoastAfterTouchdown,
"range finder was not below its minimum on the ground"): from the CI log and
BIN, RFND read 0.56 m, status Good, through the window, AGL KF height
0.640-1.805 m. The CI SITL had the CMAC terrain tile (TERR TerrH 583.536,
CHeight 0.554 on the ground, Loaded 504), so the range finder reads about
0.55 m on the ground there, above the test's fixed RNGFND1_MIN 0.5 at
7f83487786. Reproduced locally by copying the tile into the worktree and
running c34e097cc4's version of the test on the restack: same failure,
status [4], 0.653-1.753 m. With the restack's version (#34457's 22821432da,
ground clearance from the reading): GNDCLR 0.5454, MIN 0.9454, status [2],
0.545-0.822 m, pass. So the restack fixes it; the hover test also passes
with the tile (10.42 m).

F4 (bot, non-blocking): once latched after a real touchdown, a liftoff
within the 5 s window stays on the floor until the range finder passes its
minimum. DEFERRED, unchanged by the F1 fix: that fix changes what arms the
hold (a fused reading near the floor, which a real touchdown has), not what
releases it. Derived from the source, not measured: the error is bounded
by the minimum's height above the ground clearance and lasts until about
0.1 s after the first Good reading (three stored samples for the median);
after 5 s on the ground the filter is invalid anyway and re-initialises
from the first reading. Releasing it on a liftoff cue would need a flying
flag the EKF must not trust (EKF3 playbook, flight-state flags).

Pushed 2026-10-11: `pr-agl-kf-zbias` `c34e097cc4` -> `3f85870eb4` (force, autosquashed), its two commits restacked on #34457's b17402187a; tree identical to the tested restack. Mechanical gate (/pr-review checks, with the new squashed-subject scan) clean. PR replies drafted, not posted.

Reply to the AP-Review round posted 2026-10-11 (issue comment 6110169924), the text drafted above.

Pushed 2026-10-13: `3f85870eb4` -> `ad18eb6aff` (force): its two commits restacked on #34457's `a7841c86c4`, trees unchanged. Mechanical gate clean. Replies not posted yet.

Reply to the second AP-Review round posted 2026-10-13 (issue comment 6134598413).

Pushed 2026-10-14: `ad18eb6aff` -> `d9e44e3e46` (force): restacked on #34457's `04341318b9`, and the test commit's message corrected (on-ground bias std 1.0 with the final gate, 0.047 was the earlier gate). Mechanical gate clean. Replies and description not posted yet.

PR description updated and reply to the third AP-Review round posted 2026-10-14 (issue comment 6153656264).

## 2026-10-14: AP-Review round at d9e44e3e46

COMMENT, nothing blocks. The one stale line, the #34457 head in "Stacks on
#34457", was corrected in the description (a7841c86c4 -> 04341318b9, and
bd94225fe5/d9e44e3e46 named as this PR's own).

## 2026-11-02: the stacking sentence was already fixed

AP-Review's last round (2026-10-13, COMMENT at `d9e44e3e46`) asked for "the first five commits here are that PR" to be corrected. The description already reads "the first seven commits here, ending at 04341318b9, are that PR; bd94225fe5 and d9e44e3e46 are this one", so nothing to change; the bot has not re-reviewed since, as the head has not moved.

## 2026-11-06: #34457's fused floor flown under the bias state

SFD-O4 log78 (topup11 `52ec3c77`) flew #34457's fused floor on a beta that
carries this PR's AGL KF bias state; the Replay A/B is in
`../34457/README.md` (2026-11-06). This PR's own two commits
(`8745c38de2`, `f11d194786`) were not separated by that replay. Nothing to
squash.

## 2026-11-06: pushed

`pr-agl-kf-zbias` `f11d194786...21772c51af` (force): its two commits
unchanged (range-diff `=`), restacked on #34457's `717595bef8`.

### 2026-11-06: restacked as `r1106/33507-tests2` on #34457's `d8da8db695`, not pushed

`690a2229a0`, `878cb60d8d` (range-diff `=`), then `1ed5fa2dc4` raises the
floor bias-std bound 0.03 -> 0.95. Real 1.0003/1.0006; floor fusion learning
the bias 0.90/0.90; no floor gate 0.030/0.019 (the 0.030 passed the old
bound); corrected-reading-only gate 0.042/0.024. All six AGL KF tests pass
on the stack: KalmanFilter 1.0003/1.0006, FloorVelocity -0.0173 m/s,
Touchdown 0.16-0.18 m, NoCoastBelowMin 0.004 m, NoCoastAfterTouchdown
0.050-0.343 m, NoFloorHoldInHover 9.82 m.

Pushed 2026-11-06: `pr-agl-kf-zbias` `21772c51af...1ed5fa2dc4` (forced, restack). Description updated. Reply posted: https://github.com/ArduPilot/ardupilot/pull/33507#issuecomment-6690425806

### 2026-11-07: restacked as `r1107/33507-finite` on #34457's `e1c95f7d8c`

Commits 6e218cb0ef, fae59a24fc and 651b648a9b (range-diff `=`). The tree differs from 1ed5fa2dc4 only by e1c95f7d8c. UTMGlobalPosition and the six AGL KF tests pass in tests1d order: KalmanFilter 1.0003/1.0006 (bias 0.000 -> 0.344), FloorVelocity -0.0057 m/s, Touchdown 0.10-0.16 m, NoCoastBelowMin 0.004 m, NoCoastAfterTouchdown rise 0.30 m, NoFloorHoldInHover 10.41 m. Force push.

Pushed 2026-11-07: `pr-agl-kf-zbias` `1ed5fa2dc4...651b648a9b` (forced, restack). Description updated (the floor bias-std bound 0.95 and the stack sentence). AP-Review's only point at `1ed5fa2dc4` was that description sentence, so no reply.

## 2026-11-07: restacked on #34457's squash, one test fix folded, pushed

Pushed `651b648a9b` -> `a869b2ac57` (force, 19 commits to 14 with
#34457's; backup `pre-squash/33507-1107`), on #34457's `e6d636fab3`. Its
own diff is identical to the old one, and the bias state commit is
patch-identical (`b47647db89`, was `6e218cb0ef`). The bound fix
`651b648a9b` (0.03 -> 0.95) folds into its test `fae59a24fc`, now
`a869b2ac57`. The PR description still cites the old SHAs in its
stacking sentence.

## 2026-11-07 (evening): AP-Review at `a869b2ac57`, the stacking sentence

AP-Review's only ask was the description's stacking sentence, which named
the pre-squash SHAs. Already fixed: it now reads "the first twelve commits
here, ending at e6d636fab3, are that PR; b47647db89 and a869b2ac57 are
this one" (posted after the review was taken).

## 2026-11-19: on the SFD stack with #35105 (4.7.3 refresh1)

Two findings, neither on master alone.

- rerere dropped this PR's write of `rngOutOfRangeLowTime_ms` in
  `readRangeFinder()`: on earlier SFD branches #34292's old head wrote
  the same line, and the recorded resolution kept that copy. With
  #34292 re-scoped the write was gone and the floor hold never engaged
  (OpticalFlowAGLKfNoCoastAfterTouchdown 1.16 m, NoCoastBelowMin 0.60
  m). Restored as an SFD fixup.
- Since #35105 an armed Copter that has landed is on the ground in
  EKF3, which resets #32232's `movedSinceArming`; #32232's
  `readRangeFinder()` then stores the on-ground range for a range
  finder below its minimum. Those assumed samples keep the coast stop
  and the floor hold from starting, and fused at the range finder's
  noise they do not hold the height: the touchdown test coasted 1.15 m
  (0.28 m with #35105's line taken out). Timing the hold from the last
  real reading fixed the test and broke Replay (a throw's p95 velocity
  error against GPS 1.01 to 22.46 m/s: the clock is already stale at a
  liftoff from below the minimum). Kept instead: hold the AGL KF on the
  floor while the vehicle reports itself landed and the range is at or
  below the floor (SFD `1bbe577f7f`). Old logs, without the landed
  flag, replay unchanged; 40 flow and AGL KF tests pass. Master has
  neither #32232's assumed range nor the AGL KF, so this PR needs it
  only if #32232 merges first.

## 2026-11-23: same code at a new head, pushed `581ae5f429`

AP-Review's one ask at `a869b2ac57` was the description's stack line, which
had been corrected since. The bot does not review a head twice, so this
PR's two commits were re-picked on #34457's `e6d636fab3` as `7313322a93`
and `581ae5f429`. The tree is identical to `a869b2ac57`. CI and AP-Review on this head had not finished when this was written.
