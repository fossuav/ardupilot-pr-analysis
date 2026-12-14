# PR #33484 - recover horizontal velocity from a single-axis optical-flow lockout

Analysis archive for [ArduPilot/ardupilot#33484](https://github.com/ArduPilot/ardupilot/pull/33484).
Branch `pr-vel-flow-axis-gate` (andyp1per fork), base `master`, head
`853f3f2177` (15 commits) since the 2026-09-10 automated review was
answered. Every number below taken at `c3db493b9a`, which `853f3f2177`
amends by one comment in the autotest and nothing else. Real-flight
numbers are cited inline; no real-flight logs are committed here. Option bits
and log message names below are the upstream ones (AglKfForOptflow is
`EK3_OPTIONS` bit 3, the AGL KF logs as `XKFA`); the flights were flown on the
SmallFastDrone branch, where the same option is bit 4 and the message is
`XKF6`.

*Superseded 2026-10-11 (the head named above).* `853f3f2177` is history.
The posted head is `71719dd7d4` (6 commits, squashed 2026-10-08, see
"2026-10-08: squashed after flight test"), and the 2026-10-11 fixes sit on
the local branch `fix/pr-vel-flow-axis-gate` over it, not pushed (see
"2026-10-11: AP-Review round at 71719dd7d4, fixes"). Each number in this
file keeps the commit it was taken on.

## Status (one line)

**Superseded in part on 2026-09-04 - see `split-and-quality-gate.md`.** The
floor is now its own PR (#34292) and the branch has gained `EK3_FLOW_QMIN`.
Everything below about the mechanism, the flights and the Replay tuning
still stands. First outdoor acro flight 2026-09-09: three resets, two
of them re-anchoring to a velocity a fifth of truth, all at the moment the
vehicle came back above the flow tilt gate. Both fixes written
2026-09-09, and the Replay sweep that tuned the threshold is what settled
them: the range-freshness gate suppresses all three outdoor misfires and
none of the indoor recoveries.

Reviewed 2026-09-10 (automated, tridge) and answered in four commits; see
"Automated review 2026-09-10" below for what each finding produced and
which one was rejected.

Mechanism confirmed in code and in three flights, recovery Replay-tuned to a
500 ms threshold and flight-validated; the branch also carries the follow-on
near-ground flow floor (`EK3_FLOW_MIN_H`), flight-validated on a second
airframe. The PR description was rewritten 2026-09-10 to say 500 ms and to cover
`EK3_FLOW_QMIN`, the freshness gate, `XKF7` and the SITL fault injection.

## The problem

Indoor optical-flow Loiter "flyaway": on engaging Loiter after a manoeuvre the
vehicle commands a violent brake lean and departs. On a 5-inch flow quad
(MatekH743, ARK Flow, downward rangefinder, 4.7-beta6 SmallFastDrone build)
two acro-to-Loiter entries flew away while the one entry from a settled hover
held for 30 s (log A); with the AGL KF enabled the steady hold was solid but
the entries still flew away (log B).

It is not the AC_Loiter drag bug (#33318, already in that firmware), not flow
quality (`OF.Qual` ~82), not height (AGL KF valid, `HAglStd` ~0.11 m), not
yaw, and not real motion: during the runaway the vehicle is level (pitch
-0.4 deg) and the flow sensor reads zero translation (~0.003 rad/s). The
velocity is a phantom.

## The conclusion and why

Flow is fused one axis at a time, each against its own innovation gate, but
flow health is one shared `prevFlowFuseTime_ms`, and the AID_RELATIVE timeout
that would reset velocity fires only when both axes stop fusing. One axis
rejected continuously while the other passes therefore never times out; the
rejected component dead-reckons on residual accel bias without bound.

Log B, exit of the good Loiter at 74.9 s (flown, not committed):

| t (s) | XKF5.NI | FIX  | FIY        | XKF1.VN |
|-------|---------|------|------------|---------|
| 74.9  | 47      | 351  | -534       | +0.69   |
| 75.1  | 255     | -212 | -2731      | +0.18   |
| 75.9  | 255     | 37   | 2773       | -3.29   |
| 84-88 | 255     | +/-50..300 | 3700..6700 | -8.5 |

VN then ramps at a constant ~-0.6 m/s^2 to -9.7 m/s by 88 s and PN
dead-reckons to -78 m (-237 m at the second flyaway); VE stays ~-0.15 m/s
throughout, because the East-carrying axis keeps passing and keeps the shared
timer fresh. The runaway ended only at an unrelated bootstrap reset. Log A
shows the same at -3.5 m/s.

The fix tracks the fuse time per axis and, when one axis has been rejected for
longer than the threshold while the other still passes, re-anchors horizontal
velocity to the flow-implied velocity (invert the LOS model, rotate to NED,
keep the vertical component). It is gated on the AGL KF being enabled and
valid so the range used for the scaling is trustworthy; with the option off
the path is inert.

## Key findings

### 500 ms, from a Replay sweep over three logs

Log C (same vehicle, pure Loiter, `LOG_REPLAY=1`) replays trajectory-faithfully
(PN -44.6 m replayed vs -46.3 m flown), so its numbers compare to flight; logs
A/B contain acro and compare only across configurations. Peak horizontal
excursion (m) / reset count:

| threshold | log A | log B | log C   |
|-----------|-------|-------|---------|
| flight    | 221   | 246   | 46      |
| off       | 59/1  | 55/1  | 45/0    |
| 1000 ms   | 11/7  | 6/8   | 17/7    |
| 500 ms    | 4/10  | 4/23  | 5.5/10  |
| 300 ms    | 7/18  | 4/38  | 3.2/20  |
| 150 ms    | -     | -     | 12.5/48 |

500 ms is near-minimum on all three without the thrashing 300 ms causes and
the over-firing below it (re-anchoring to noisy flow on brief legitimate
rejections). The branch uses 500 ms (`FLOW_AXIS_LOCKOUT_MS`).

### EK3_FLOW_MAX is not the lever

Log C flew at 7.4 rad/s (the sensor maximum) and still flew away; replaying
log A at 7.4 vs the flown 2.5 is byte-identical; raw flow exceeds 2.5 rad/s
in 0.4-1.5% of samples, and the lockout happens at near-zero flow rate. It is
the innovation gate, not the rate clamp. Widening `EK3_FLOW_I_GATE` admits
genuinely bad flow and was rejected for that reason.

### Position snap on recovery: tried, flown, reverted

The obvious follow-on - also snap the locked axis's position back to a
pre-lockout anchor advanced by the recovered velocity - was built as an option
bit and flown on the same floor. It re-anchored to a stale anchor during the
frequent lockouts, jumped EKF position 0.7-1.9 m at each of 14 recoveries,
tripped "flow aiding unhealthy", and made the hold worse (PN std 1.1 m, ~4 m
wander vs ~0.3 m the flight before). Neither Replay nor SITL can exercise it:
clean SITL dead reckoning does not drift, so there is no phantom position for
a snap to remove. Verdict: a 500 ms velocity recovery re-anchors often enough
that residual position drift is small; a snap has nothing reliable to remove.

### What the recovery cannot fix: a wrong height

On a second airframe (4-inch flow quad, log58, SmallFastDrone firmware
1737eb04) the reset fired twice and the vehicle still leaned to one motor.
The EKF had done a false climb (`VD` -0.2 m/s, `AZ` +0.48, baro primary near
ground) so the flow-scaling height inflated 0.16 -> ~1.0 m against a true
0.2 m; with the height 5x wrong every flow update re-rails both axes
immediately. That is the vertical stack's problem (#33359, #33507, #33478),
not this PR's.

### The near-ground floor (`EK3_FLOW_MIN_H`, same branch)

A distinct lockout at the very end of the same airframe's logs 65/66: the
vehicle settled onto the floor unseen (EKF thought 1.5 m, rangefinder 1-4 cm)
and below ~10 cm the ARK Flow cannot focus. `OF.Qual` still read 63-102 while
`FIX/FIY` railed 463 -> 4188 -> -6745; the EKF handed the controller a
confident phantom `VE` of -1.05 m/s while stationary on the floor and Loiter
braked it to +14 deg of roll. The rangefinder was correct down to 1 cm, so the
floor gates flow on rangefinder height: below `EK3_FLOW_MIN_H` (default
0.1 m) in flight the flow is treated as zero motion, which also makes the
lockout reset re-anchor to zero rather than to garbage. Fixing this in the
controller instead would have it reason about flow focus physics; the defect
is that the EKF reports a phantom with a small covariance.

Flown on the 4-inch quad, log67 (not committed), on the descent through the
floor (rangefinder 0.115 -> 0.054 m), log65/66 vs log67: `FIX/FIY`
+/-2000-6700 -> +/-200-500; `NI` pinned 255 -> 3-40; phantom `VN/VE` +/-0.5 ->
+/-0.1 m/s; DesRoll/Pitch +/-14 -> +/-2 deg; lockout-reset messages at disarm
-> none. Operator: "althold type behaviour close to the ground but no sudden
lean". Known limit: zeroed flow does not pin velocity against a continuous
strong divergence force (a 1.5 m/s^2 accel bias ran to 27 m/s in an early
test); that is not the near-ground failure, which is bad flow on a nearly
stationary vehicle, so it is out of scope.

### Diagnostic signature and mitigation

`XKF5.NI` pinned at 255 with one of `FIX`/`FIY` small and the other in the
thousands, no "stopped aiding" message, and one of `VN`/`VE` ramping linearly.
Until the fix is in, engage Loiter only from a settled hover: both clean holds
entered below 0.2 m/s; every flyaway was an acro-to-Loiter switch at speed.

### Flight-tested in acro 2026-09-09: the recovery misfires at the tilt gate

First outdoor acro flight of the recovery (log7, not committed). Outdoor
BF_X quad, `EK3_SRC_OPTIONS=8` so a flow-only core ran beside a GPS core on
the same sensors, 1927 m of ACRO path at 14.0 m/s median and 20.6 m/s p95.
`EK3_FLOW_QMIN=0`, so the quality gate from `split-and-quality-gate.md` was
disabled and every lockout re-anchored.

`XKF7.FVC` reached **3** on the flow core, while only two statustexts were
emitted. Two of the three re-anchored to a badly wrong velocity:

| # | t (s) | cos(tilt) | flow core abs V before -> after | raw GPS |
|---|---|---|---|---|
| 1 | 217.376 | 0.732 (43 deg) | 13.98 -> **6.58** | 12.28 |
| 2 | 241.076 | 0.749 (42 deg) | 14.67 -> **2.87** | 12.71 |
| 3 | 241.576 | 0.792 (38 deg) | 4.31 -> 14.77 | 14.61 |

Steps of 8.6 and 12.5 m/s in one 100 ms sample; reset 3 was reset 2's
cleanup half a second later. Harmless on this flight only because the flow
core was never primary. On a flow-only vehicle each is a large velocity
step into the position controller at speed.

**It is not the 500 ms threshold.** All three fired in the first samples
after `cos(tilt)` climbed back through `DCM33FlowMin` (0.71). That gate
stops flow fusion and AGL KF range fusion together, so it both creates the
single-axis staleness the lockout detects and leaves `aglKfH` coasting at
the moment `ResetVelocityToFlow` needs it as a scale factor. Measured on
this flight:

- 28.6% of the ACRO segment sat below the gate - 15 runs over 0.5 s,
  longest 4.0 s - against 0.0% and 2.3% in the two LOITER segments. No
  indoor log in this record could have shown this.
- Through those windows the AGL KF coasts systematically low, because
  `aglKfV` holds a 1-2 m/s phantom descent and integrates it. Error
  against the tilt-corrected rangefinder: 0.22 m RMS below 18 deg of
  tilt, 0.40 m at 18-32 deg, 0.61 m at 32-45 deg, **2.18 m at 45-53 deg**,
  2.65 m beyond. Worst single sample -6.40 m.
- At reset 2, `aglKfH` was 2.20 m against a true vertical AGL of 6.23 m.

*Derived from the source*: `ResetVelocityToFlow` inverts the LOS model, so
the recovered velocity is linear in `range = heightAboveGndEst /
prevTnb.c.z`, and with bit 3 set `heightAboveGndEst` is `aglKfH`. A height
at a third of truth scales the re-anchor by the same third, which is the
direction and roughly the magnitude observed.

This is the same class as "What the recovery cannot fix: a wrong height"
above, and it revises the conclusion drawn there. That finding put a
5x-wrong flow-scaling height down to the vertical stack and called it not
this PR's problem. It is still the vertical stack's fault that the height
is wrong, but the reset consumes that height without checking it, and here
it consumed one whose staleness was already knowable from
`lastAglRngFuseTime_ms`. The fix below is cheap and belongs on this side.

### Proposed fix 1 (written 2026-09-09): gate the reset on range freshness

The reset requires `aglKfValid`, which survives 5 s without a range
fusion - long enough for the height to coast metres low. #33478 computes
`aglKfRngCurrent` (500 ms since the last fusion) for its velD gate;
master does not carry the `aglKfRngGapMax_ms` constant, but it does carry
`lastAglRngFuseTime_ms` and `aglKfValid`, so this branch can define its
own freshness window without stacking on #33478.

All three of these resets had been without range for longer than 500 ms,
so the gate would have suppressed all three. The open question is whether
it also suppresses the recoveries logs A/B/C wanted. That is answerable
without flying: rerun the existing Replay sweep with the gate in, on all
three logs, and read the excursion/reset table the same way. If the
indoor peaks stay near their 500 ms values the gate is free.

Consider pairing it with a blended rather than stepped re-anchor. 12.5 m/s
in one 100 ms sample is not a correction a position controller can absorb,
and the position-snap experiment already in this record shows that big
instantaneous corrections on this path make hold quality worse, not
better.

### Proposed fix 2 (written 2026-09-09): make the reset count visible

`flowVelResetWindowCount == 1` gates the statustext to once per
`FLOW_RESET_WINDOW_MS` (10 s) while `FLOW_RESET_MAX_IN_WINDOW` allows 5,
so up to four resets per window are silent. On this flight that read as
"two resets" when there were three, and the missing one was the
interesting half of a pair. `XKF7.FVC` has the truth but nobody reads it
live. Either put the count in the message or emit on every reset and let
the existing `flow aiding unhealthy` message carry the churn warning.

### Both fixes written 2026-09-09, and the open question is answered

`SmallFastDrone-4.7.1-beta` over base `fd37f6f5fa`:

| fix | commit (beta branch) | commit (this PR) |
|---|---|---|
| 1 range freshness | `23299c535c` | `bfb41f69a1` |
| 2 reset count visible | `ad8cc7fbf3` | `e49918639e` |

Both pushed to the PR 2026-09-10 and explained in
<https://github.com/ArduPilot/ardupilot/pull/33484#issuecomment-5617276651>,
which states the master caveat rather than leaving a reviewer to find it.

Fix 2 took the "emit on every reset" option rather than the count-in-the-
message-once option, and carries the running `flowVelResetCount` so the
statustext lines up with `XKF7.FVC`. The window still bounds the traffic:
`flowVelResetUnhealthy` sets at `FLOW_RESET_MAX_IN_WINDOW`, feeds
`flowFusionTimeout` in `AP_NavEKF3_Control.cpp:326`, drops the filter out
of `AID_RELATIVE`, and the reset path is gated on `AID_RELATIVE`, so five
messages per window is the ceiling. *Derived from the source, not
measured.*

**Withdrawn 2026-09-10, and it was labelled derived for exactly this
reason.** The derivation missed that the window has to be *reached*. It only
restarts on a reset more than `FLOW_RESET_WINDOW_MS` after the one that
opened it, so a reset period T reaches `floor(10000/T) + 1`, and
`FLOW_RESET_MAX_IN_WINDOW` needs T <= 2.5 s. For T between 2.5 s and 10 s the
count tops out at 4, `flowVelResetUnhealthy` never latches, and the messages
continue indefinitely - at T = 2.6 s that is 0.385 Hz against the old code's
0.096 Hz. Leaving `AID_RELATIVE` additionally needs `bodyOdmFusionTimeout`
(`Control.cpp:313`), so a vehicle fusing body odometry alongside flow never
leaves it and keeps resetting either way. There is no ceiling; the reset rate
is the only bound.

Fix 1 defines its own `FLOW_RESET_RANGE_MAX_AGE_MS` (500) locally rather
than using this branch's `aglKfRngGapMax_ms` member, so it ports to this
PR without stacking on #33478, as argued above. Independence of *code* did
not buy independence of *evidence*, though - see the master Replay result
below. The 500 ms is now justified against `AP_NavEKF3_Measurements.cpp`'s
own three-sample median freshness bound, which is on master, rather than
against #33478's constant, which is not.

The gate sits in the outer condition, not on the reset branch. On the reset
branch a stale range falls through without refreshing `flowFuseTimeAxis_ms`,
so the lockout predicate stays true on every later sample and the
low-quality branch above is re-evaluated on each one - a single poor sample
then latches `flowVelResetUnhealthy` for the flight. Found in review
2026-09-10, before anything was pushed.

#### The Replay sweep, rerun with the gate in

This is the measurement the section above asked for, and it is decisive:
**the gate is free.** Run 2026-09-09 at the commits above, gate present
vs the same tree with `23299c535c` reverted, everything else identical.

| log | resets, no gate | resets, with gate | peak excursion, either way |
|---|---|---|---|
| log7 (outdoor acro) | 3 | **0** | - |
| A | 10 | 10 | 2.8 m |
| B | 14 | 14 | 19.5 m |
| C | 5 | 5 | 28.6 m |

All three outdoor misfires are suppressed and not one indoor recovery is.
The indoor excursions are identical to the metre either way, which is the
stronger half of the result: the gate does not merely leave the reset
count alone, it leaves the trajectory alone.

**That result belongs to this branch, not to master (2026-09-10).** Replayed
on the PR's own master-based tree the same log fires **two** resets with the
gate and two without - it suppresses nothing there, because on master the
range is fresh at both. The 3 -> 0 above was measured on
`SmallFastDrone-4.7.1-beta`, which carries the AGL KF work of #33359 and
#33478; something in that stack is what lets `lastAglRngFuseTime_ms` go
stale at the tilt-gate crossings. Both write sites for that timestamp are
identical on the two trees, so the difference is in the surrounding
conditions and has not been run down. The commit against #33484 therefore
cannot claim this measurement, and says so.

The mechanism is the obvious one once measured. Indoors the rangefinder
is in range and the AGL KF keeps fusing it, so the range is always fresher
than 500 ms at the moment the lockout fires. Outdoors on log7 the
rangefinder was above its range and the tilt gate had stopped range
fusion, which is the same event that created the lockout.

**These excursion numbers are a different measurement from the threshold
sweep table earlier in this file, not a correction to it.** That table was
taken on the tuning branch at its own head; this one is base `fd37f6f5fa`
plus the six 2026-09-09 fixes, which include a `getHAGL` change and three
ground-effect changes. Read each table internally, not across.

Two notes on method, because both cost time:

- Replay logs its re-run cores at `C+100`; `C<100` in the output BIN is
  the original flight passed through. Reading `XKF1` without filtering
  reproduces the flight's own peak excursion exactly and looks like a
  result. `Tools/Replay/check_replay.py` is where that convention is
  written down.
- `XKF7`'s format record is lost to a reader desync in these logs, so the
  reset counts above are counted from the statustexts Replay emits. That
  is sound here only because the source logs were checked and carry none
  of their own: log C has 44 `MSG` records and not one is reset-related.

#### Still outstanding

- The blended re-anchor. Not attempted; still the right next question,
  and still a separate commit if it is done.
- Whether `SIM_FLOW_OFS` can drive a `DCM33FlowMin` crossing, which is
  what an autotest for the tilt-gate case would need. Not investigated.
  The existing `EK3_FlowAxisLockoutRecovery` passes with the gate in, so
  the recovery itself is still covered; what is uncovered is the misfire.

### Validation route for both

log7 carries `LOG_REPLAY=1`, so the acro half replays; logs A/B/C give the
indoor half. Both are the existing sweep harness, not new work. A SITL
test for the tilt-gate case would need a manoeuvre that crosses
`DCM33FlowMin` with flow enabled, which `SIM_FLOW_OFS` does not currently
provide - worth checking whether it can before assuming an autotest is
possible here.


### Automated review 2026-09-10, and what it changed

tridge's automated pass at head `bfb41f69a1`
(<https://github.com/ArduPilot/ardupilot/pull/33484#issuecomment-5617566098>)
went to REQUEST CHANGES and retracted its own earlier clearance of the
unhealthy latch. Four findings; three produced code, at `7e7a8dfca1`,
`ccf347a03d`, `a37d21b29e` and `c3db493b9a` (now `853f3f2177`).

**The latch did not gate the reset.** Confirmed, and this record had
reached the same place independently - see "Withdrawn 2026-09-10" above,
written before the review arrived. `flowVelResetUnhealthy` only forced
`flowFusionTimeout`, and leaving `AID_RELATIVE` also needs
`bodyOdmFusionTimeout` (`AP_NavEKF3_Control.cpp:318`), so a vehicle fusing
body odometry alongside flow stayed in `AID_RELATIVE` and kept
re-anchoring to flow the filter had just called untrustworthy. The reset
condition never tested the latch, and `readyToUseOptFlow()` gates entry to
flow aiding, not its continuation. Fixed in `7e7a8dfca1`. *Derived from
the source, not measured*: the case needs body odometry alongside flow,
which none of the flights in this record had.

**The staleness guard was untested.** Confirmed. The review reverted
`bfb41f69a1` under mutation and the suite still passed, with a control
(forcing `ResetVelocityToFlow` to return false) that did fail. Reproduced
here from the test's own setup: all three subtests flew with the range
finder in range throughout, so no leg ever entered the 500 ms to 5 s
window the commit exists to close.

Closed in `c3db493b9a`. The leg that works is not the obvious one: a fault
injected while the range is fresh is recovered by one reset, and that
reset re-anchors velocity to the faulty flow, so `XKF5.NI` drops to zero
and the lockout genuinely ends - leaving nothing to defer by the time the
range goes stale. Measured on the failing run: reset at t=31.6 s, range
stale from 31.54 s, `NI` zero from 31.64 s onward. The range finder has to
go out of range *first*, with the fault injected into the window.

Mutation result at `c3db493b9a`, run locally:

| tree | `EK3_FlowAxisLockoutRecovery` |
|---|---|
| as committed | PASS |
| `rangeCurrent` forced true | FAIL, "Failed to receive text: recovery deferred" |

One trap worth recording: the first mutation attempt reported PASS because
it left `FLOW_RESET_RANGE_MAX_AGE_MS` unused, `-Werror` failed the build,
and `./waf copter | tail -2` returned the exit status of `tail`. A
mutation run has to check that the mutant actually built.

**A stale range also suppressed the low-quality latch.** Confirmed: the
guard sat in the outer condition, above both branches, so a genuine
lockout with a stale range gave no recovery, no latch and no message.

The suggested fix - hoist the quality branch above the guard - is the
arrangement this record already rejected on 2026-09-10, and it is
**rejected again for the same reason**. With a fresh range the reset
refreshes `flowFuseTimeAxis_ms` and the lockout predicate goes false, so
the quality branch is evaluated once per episode. With a stale range
nothing refreshes those timers, the predicate stays true for the whole
stale window, and the quality branch would be re-evaluated on every sample
in it - roughly 45 samples at 10 Hz against 1. A single transient poor
sample would then latch `flowVelResetUnhealthy` for the rest of the
flight.

`ccf347a03d` separates the reporting from the latching instead: the
staleness test gets its own branch, above the quality branch, and emits
"flow recovery deferred, range stale" rate limited to 10 s. The
diagnosis is back, the latch exposure is unchanged, and the message says
why nothing happened rather than what the sample quality was.

The message text was deliberately made disjoint from the reset's. The
first attempt read "flow vel reset deferred", which contains "flow vel
reset" as a substring - the autotest's own no-reset assertion matched it,
and so would anyone grepping a flight log.

**The reset covariance ignored the inverse tilt rotation.** Confirmed, and
worse than the review reported. Propagated independently here rather than
taking the review's table: for a pitch-only tilt the true variance on the
tilted axis is 0.99x the value set at level, 1.37x at 30 deg and **2.12x**
at the `DCM33FlowMin` limit of 0.71 - the review's 1.74x is a different
tilt axis. `P[4][5]` is zero for pitch-only and non-zero for combined roll
and pitch, as reported. *Derived, not measured*, with flow noise
0.25 rad/s, range 5 m, `aglKfP[0][0]` 0.25 and `P[6][6]` 0.25.

`a37d21b29e` propagates the full `M^-1 Sigma M^-T` with the shared range
and vertical velocity errors, so `Sigma` is not diagonal either. The
closed form written into the code was checked against a numerical
`M^-1 Sigma M^-T` over 2000 random tilts: worst deviation 2.3e-12.

It also fixes something the review did not flag. `range` is
`aglKfH / prevTnb.c.z` (`AP_NavEKF3_OptFlowFusion.cpp:326`) and `c.z` is
the determinant, so the AGL KF height variance needed `1/det^2` on the way
in and did not have it.

Reachability, which narrows what this is worth: `UpdateAglKf` gates range
fusion on the same `prevTnb.c.z < DCM33FlowMin` at `:951`, so with the
freshness guard in, a reset can only fire within 500 ms of a range fusion,
and the high-tilt end of the table is only reachable transiently after a
crossing back up through the gate.

The review was answered on the PR at
<https://github.com/ArduPilot/ardupilot/pull/33484#issuecomment-5621151416>,
posted 2026-09-10 after `853f3f2177` was pushed. It carries the sweep table
above, including the caveat that the three commits were not isolated from
each other in it.

### Cross-PR: the freshness guard and the rangefinder ceiling

`lastAglRngFuseTime_ms` advances only when a range sample is actually
fused into the AGL KF (`:963`, `:1019`), and `UpdateAglKf` returns early
when there is no `rangeDataToFuse` at all (`:942`). Above the range
finder's maximum range it therefore stops advancing, and 500 ms later this
recovery is disabled - which is exactly the regime #33585 exists to keep
flying in. Both behaviours are defensible alone; together a vehicle using
that option to stay airborne above the range finder has no lockout
recovery while it is up there. Raised by the review, not yet decided, and
it wants deciding across the two PRs rather than emerging.

**Decided 2026-09-11, and the exposure is a 4.5 s slice rather than "while it
is up there".** Walking the timeline above the ceiling, where no range sample
is ever `Good` so `rangeDataToFuse` stays false:

| time since last range fusion | recovery | owed to |
|---|---|---|
| 0 to 500 ms | fires as before | - |
| 500 ms to 5 s | **deferred** | this PR's guard |
| beyond 5 s | already unavailable | pre-existing |

The third row changes the answer. `UpdateAglKf` clears `aglKfValid` once
`imuSampleTime_ms - lastAglRngFuseTime_ms` passes `aglKfRngTimeout_ms`, which
is 5000 (`AP_NavEKF3_OptFlowFusion.cpp:902`, acted on at `:967-972`), and the
recovery block's own precondition is
`option_is_enabled(AglKfForOptflow) && aglKfValid`. So beyond 5 s there was
never any recovery up there to lose, before this PR or after it.

What the guard actually removes is the 500 ms to 5 s window - and that is
precisely the window in which `aglKfH` is coasting on IMU integration with no
range correction, which is the condition that produced the three outdoor
misfires above (`aglKfH` 2.20 m against a true 6.23 m at the worst). The slice
removed is the slice measured to be wrong. That is the fix working, not a
regression against #33585.

The structural point underneath is the part that wants a decision rather than a
measurement: the recovery is hard-gated on the AGL KF, while the flow fusion it
recovers is not. `heightAboveGndEst` falls back to `terrainState - pd` and then
to the SRTM altitude (`:306-314`), so above the ceiling #33585 keeps flow
*fusion* alive on a height source the *recovery* structurally cannot use.
Extending recovery into that regime means scaling the reset from whichever
source `FuseOptFlow` actually used, and gating freshness on that same source
rather than on `lastAglRngFuseTime_ms`. That is a feature, and it belongs to
whichever PR wants to own it - not a defect in either as they stand.

One tidy-up owed at merge, whichever lands second: #33585 already carries
`aglKfRngGapMax_ms = 500` as a `static constexpr` in `AP_NavEKF3_core.h:1355`
(from #33478), answering the same "is the range current" question for the
`v_agl` decay and for `aglKfRngCurrent` in `AP_NavEKF3_PosVelFusion.cpp:768`.
This PR deliberately defines its own local `FLOW_RESET_RANGE_MAX_AGE_MS = 500`
so it does not stack on #33478. Correct for independence, duplicated once both
are in.

**Correction, same day: the last sentence of this section as first written was
wrong.** It said "no flight or SITL run in this record flies above the range
finder ceiling with the lockout present". log7 does exactly that, and it is the
flight this guard was written from. `optflow_horizontal_velocity_lockout.md`
says so directly: "On log7 the range finder was above its range and the tilt
gate had stopped range fusion - the same event that created the lockout, which
is why the two coincide." The error was mine, from deciding the question off the
source without opening the flight record that answers it.

What the flight evidence adds, and it is the stronger form of the decision
above:

- **Above the ceiling with the lockout present, every recovery the vehicle got
  was a misfire.** All three of log7's resets fired in the first samples after
  `cos(tilt)` climbed back through `DCM33FlowMin`, two of them re-anchoring to
  roughly a fifth of truth (13.98 -> 6.58 and 14.67 -> 2.87 m/s against 12.28
  and 12.71 raw GPS). So losing recovery in that regime is not a cost to trade
  against #33585; on the only flight that has been there, recovery was wrong
  every time it fired.
- **The Replay sweep prices it.** 3 resets without the gate, 0 with it on log7,
  while logs A, B and C keep all 10, 14 and 5 of their indoor recoveries and
  their peak excursions are identical to the metre either way.
- **The middle row of the table above is measured, not derived.** The tilt gate
  produced 15 blind runs longer than 0.5 s with the longest at 4.0 s, so every
  measured misfire sits inside the 500 ms to 5 s window, and `aglKfValid`'s 5 s
  timeout would not have fired on any of them. The guard is the only thing that
  catches them.

The bottom row - a sustained stay above the ceiling, beyond 5 s - is no longer
purely derived either. **log8 (SFD-O4, 2026-09-09) is that regime, measured.**
Its 88 s acro segment ran at 17.3 m/s mean and ~29 m mean AGL (max 61) against
the same `RNGFND1_MAX=15`, and the range finder returned nothing for about 96%
of it (`RFND.Stat` median 1, mean 1.04). What the flow lane did there was not
misfire a recovery - it took six `stopped aiding` / `started relative aiding`
dropouts between 129.6 s and 201.6 s and accumulated **493 m** of position
error, which later false-tripped the SRCF offset detector. See
the private analysis repo.

That is the bottom row happening: with no range fusion for most of 88 s,
`aglKfValid` is false, the recovery block cannot run, and the vehicle takes the
`flowFusionTimeout` demote instead. The cost above the ceiling is real and large,
and none of it is owed to this PR's guard - it is what the regime does already.
It also says what the fix for that regime is, and it is not extending an
AGL-KF-gated recovery into it: it is giving flow scaling a height source that
survives up there, which is what #33585 and #34361 are for.

Two cautions on log8, because it is easy to over-read:

- Its firmware is `V4.7.0 (f856f69f)` on `sfd-srcf-origin-fixes`, not log7's
  `V4.7.1 (797f6854)` on `SmallFastDrone-4.7.1-beta`, and the record notes no
  `flow vel reset (axis lockout)` statustext and no `XKF7.FVC`. **Whether the
  recovery was even compiled into that build is not established**, so log8 is
  evidence about the regime, not about the recovery firing in it.
- Its six dropouts are the `flowFusionTimeout` path - both axes stale for 5 s -
  which is a different event from the single-axis lockout this PR addresses. The
  record does not count single-axis lockout episodes on log8, or on any log. See
  the open item below.

### Hypothesis, untested: a fresh range can still be the wrong range

Raised by log8's profile, not measured, and the `.bin` is not on this machine.
After a gap longer than `aglKfRngTimeout_ms`, `UpdateAglKf` hard-resets
`aglKfH` from a single tilt-corrected reading and immediately sets
`lastAglRngFuseTime_ms` and `aglKfValid` (`AP_NavEKF3_OptFlowFusion.cpp:981-991`).
So one `Good` sample re-opens the recovery window for 500 ms. High above the
ceiling, any `Good` sample is by construction a short reading - at most
`RNGFND1_MAX` against a much larger true AGL - so `aglKfH` would be reset low
and a reset firing inside that window would scale velocity by roughly
`RNGFND1_MAX / true AGL`. On log8's numbers that is about 15/29, a factor of two.

The freshness guard does not catch this, because the range genuinely is fresh.
It is the same failure as the log7 misfires by a different route: not a stale
`aglKfH`, but a freshly wrong one.

### Open: nothing counts lockout episodes, only resets

Every count in this record is of *resets that fired* (log7's three, the Replay
sweep's 10/14/5) or of *aiding dropouts* (log8's six). Nothing counts how often
the single-axis lockout condition - one axis stale beyond
`FLOW_AXIS_LOCKOUT_MS` while the other still passes - was actually entered. That
is the denominator: it says how often the recovery gets a chance to act, and
therefore what fraction of chances it takes and how many it declines.

On log7 the tilt gate alone produced 15 blind runs longer than 0.5 s in the acro
segment against three resets, so the two numbers are not close and the gap is
not explained. It is worth logging the condition rather than only its
consequence - the counter already exists for resets (`XKF7.FVC`), and an episode
counter beside it would cost one field.

Whether it can occur depends on whether any `Good` samples appear that far above
the ceiling. `RFND.Stat` mean 1.04 against a median of 1 says the status was not
always NoData, but not what the excursions were. **Checkable directly from
log8.bin**: look for `Good` status samples during the acro segment and whether
any fall within 500 ms of a single-axis lockout. Until then this is a mechanism
with a plausible route and no evidence that it fired.

### The Replay sweep at the reviewed head (2026-09-10)

The three code changes above all touch the filter, so they were replayed
rather than argued. Before is `bfb41f69a1` in a separate checkout, after is
`c3db493b9a` in the working tree, both built as `tool/Replay` from their own
tree and confirmed to differ by md5; `EK3_OPTIONS=24` sets `AglKfForOptflow`
on this master-based tree, as the earlier sweeps did.

| log | resets before | resets after | unhealthy | deferred after | peak before (m) | peak after (m) |
|---|---|---|---|---|---|---|
| A | 9 | 9 | 0 | 0 | n/a | 3.4 |
| B | 17 | **16** | 1 | 0 | 2.56 | 3.2 |
| C | 5 | 5 | 1 | 0 | 28.64 | 28.6 |
| log7 | 2 | 2 | 0 | **3** | 113.15 | 113.1 |

Two things in that table are the point.

**log7 reports three deferrals where it previously reported nothing.** The
freshness guard was already in the before tree, so those three stale-range
lockouts were skipped silently on this tree as well. That is the case the
review called the worst reporting case, and it is not hypothetical: this
flight has three of them. `ccf347a03d` is what makes them visible.

**log B loses exactly one reset**, 17 to 16, and it is the one log in the
set that latches `flowVelResetUnhealthy`. That is the reset the latch should
have blocked and did not, so `7e7a8dfca1` is measured here rather than only
derived - though with one log and one event, "consistent with" is as far as
it goes. Its peak excursion grows 2.56 to 3.2 m, which is the price of
stopping one reset earlier and handing the vehicle back; against 55 m with
the recovery off and 246 m flown, it is not a regression worth trading the
latch for.

C and log7 are unchanged to 0.1 m, so the covariance change is not moving
the trajectory on this evidence. That is the reassuring half: it corrects an
over-confidence that the near-level indoor case barely exercises.

**These numbers are a different measurement from either table above, not a
correction to them.** Both earlier tables were taken on
`SmallFastDrone-4.7.1-beta`; this one is the PR's own master-based tree.
Read each internally. log A's before peak is missing because the log reader
aborted on that run's output BIN - see the method note in
the private analysis repo.

Reproduce:

```sh
export AP_LOG_ROOTS=<log-root>:<support-root>
python3 .claude/skills/log-analyze/replay_sweep.py --topdir <before-checkout> \
    --label before --out before.json --param EK3_OPTIONS=24 <logs...>
python3 .claude/skills/log-analyze/replay_sweep.py \
    --label after --out after.json --param EK3_OPTIONS=24 <logs...>
python3 .claude/skills/log-analyze/replay_sweep.py --compare before.json after.json
```

## What is here

```
33484/
  README.md    <- this file
```

No real-flight logs are committed. Logs A, B, C (5-inch quad) and 58, 65, 66,
67 (4-inch quad) are cited by number only. The two autotests' SITL BINs could
be added under data/.

## Reproduce

```
git checkout pr-vel-flow-axis-gate
./waf configure --board sitl && ./waf copter
Tools/autotest/autotest.py --no-configure test.Copter.EK3_FlowAxisLockoutRecovery
Tools/autotest/autotest.py --no-configure test.Copter.EK3_FlowMinHeightFloor
```

The first injects `SIM_ACC1_BIAS_X=1.5` under optical-flow ALT_HOLD with
`EK3_OPTIONS=8`: the reset fires and velocity stays bounded; with the option
cleared no reset fires and groundspeed diverges past 4 m/s. The second hovers
at 3 m with the floor at 5 m and injects `SIM_FLOW_OFS_X=0.7`: floor active
bounds groundspeed below 1 m/s, floor off lets it exceed 1.5 m/s. The Replay
sweep and the position-snap result are real-log only.

## Branches and people

- `pr-vel-flow-axis-gate` - the PR branch (10 commits at the time of writing:
  recovery, autotest, 500 ms, `XKF7` diagnostics, reset-churn demotion,
  option-bit fix, `SIM_FLOW_OFS`, `EK3_FLOW_MIN_H` and its autotest).
- Author: @andyp1per. No review yet.
- 2026-09-29: the two `SIM_FLOW_OFS` commits (SITL, AP_OpticalFlow) are now
  their own PR, #34533 (`pr-sitl-flow-ofs`, `c70437775c`), split out at the
  2026-09-23 dev call. This branch and #34292 carry them patch-identical
  until it merges; drop them from here on the rebase after that.
- Related: #33359 / #33507 (the height stack the log58 case needs), #33498
  (the yaw-drift trap found on the same 4-inch airframe), #33497 (its flow
  sensor's half-rate fault).

*Superseded 2026-10-11 ("No review yet", and the ten commits).* Wrong
since 2026-09-10: tridge's automated review answered at `bfb41f69a1`
(2026-09-10), the round at `853f3f2177` (2026-09-12), and the AP-Review
bot, whose report at `71719dd7d4` is answered in the last section. The
branch is the six commits listed under "2026-10-08: squashed after flight
test", and `EK3_FlowMinHeightFloor` in "Reproduce" left with the floor for
#34292 on 2026-09-04.

## Round of 2026-09-12 (tridge AI review at 853f3f2177), fixed 2026-10-03

On local branch fix/33484 (not pushed), over head 4317016b8b. SITL (tier 2).

The latch needed five resets in a tumbling 10 s window, so no steady cadence
slower than one reset per 2.5 s ever latched (the review's case was 2.6 s).
A sliding window alone has the same threshold for a steady cadence (window /
4), so the fix is both: the last five reset times kept in a ring and the
window widened to 20 s (latches at a 5 s cadence or faster). The ring is also
cleared on the ground with the latch.

A steady SIM_FLOW_OFS gives exactly one reset (the reset adopts the faulty
axis and the lockout ends), so the new leg flips the offset sign every 4 s.
Fixed: resets 30.5 35.5 39.5 43.5 47.5 s, latched on the fifth. PR head and a
sliding 10 s window: ten resets, no latch. Removing !flowVelResetUnhealthy
still passes, because the latch also takes the filter out of AID_RELATIVE;
that guard only matters while body odometry holds relative aiding, which no
test covers. Replay of the 14 cached logs: no difference.

### Superseded 2026-10-11: "cleared on the ground with the latch"

True only when a flow sample arrives. At `71719dd7d4` the latch, the reset
ring and the pause were cleared in the `onGround` branch of
`detectOptFlowTakeoff()`, which runs only from `writeOptFlowMeas()`, so a
sensor that sends nothing between landing and the next arm carried all
three into the next flight (AP-Review finding L3). Measured in SITL at
`71719dd7d4` with the test leg added on 2026-10-11 (below): after the
re-arm `XKF7.FVU` read 1 in 359 of 359 core-0 records over 39 s and core 0
never restarted relative aiding. Fixed by `d4945f5510`. The paragraph above
is left because the ring and the 20 s window it describes are unchanged.

## Codex cold read of the pause and backoff (2026-10-03)

- The backoff and reset history clear on EKF `onGround`, which on a copter is
  the disarmed state, so a mid-air disarm and re-arm starts again at 5 s.
  Benign (a shorter pause, not a hazard), but the message said "on the
  ground"; amended to say what the flag means.
- A zero timestamp as the "no pause" sentinel can collide at the 49.7-day
  `millis()` wrap. Codebase-wide convention; not changed.

### Superseded 2026-10-11: "clear on EKF onGround"

They cleared on `onGround` only inside `detectOptFlowTakeoff()`, so only
when a flow sample arrived while disarmed; see the note under the
2026-09-12 round above. From `d4945f5510` they clear on every filter step
while `!motorsArmed`, in `controlFilterModes()` before `setAidingMode()`
and before any flow fusion that step. Both branches of `detectFlight()`
set `onGround = !motorsArmed`, so this is the same state on every vehicle
and the mid-air disarm behaviour above is unchanged (derived from the
source, not measured). Q25v1's firmware `7b0e4dd8` already cleared on every
step while disarmed, by another route: it carries #32232's `3ebeb38816`,
whose `detectMovementSinceArming()` runs from `controlFilterModes()` and
holds the clear in its `onGround` branch. No Q25v1 flight can show the
carry-over.

Pushed 2026-10-03: 4317016b8b -> 59ca8fc5e5 (fast-forward: registration re-indent, the pause-and-backoff commit, its test).
Reply posted 2026-10-03: https://github.com/ArduPilot/ardupilot/pull/33484#issuecomment-5973749867
Pushed 2026-10-03: 59ca8fc5e5 -> 4e9409406a (QMIN wording, fast-forward). Description rewritten and posted 2026-10-03 (pause design, testing lists only asserted cases, QMIN corrected).

## Stacked under #34630 (2026-10-05)

Head observed 2026-10-05: `669172801f` ("say what the low-quality lockout
latch stops in XKF7.FVU"), committed 2026-10-05 09:31, on a squashed 7+1
commit series. That squash is not recorded above; the last entry names
`4e9409406a`, which is no longer an object in the checkout.

#34630 stacks on this PR and #34543 to show each reset on the OSD lane item
(see [34630](../34630/README.md)). Two things there bear on this record:

- The per-reset statustext from "Proposed fix 2" stays on by default.
  #34630 adds `EK3_OPTIONS` bit 6 (bit 4 when this note was first
  written; moved 2026-10-05 12:59) to quiet it for an operator watching the
  OSD. Muting it outright was written and dropped against the log7 finding
  above.
- With bit 6 set, the Replay sweep's `'flow vel reset'` needle counts only
  "flow vel resets paused" messages, one per burst. Replay with bit 4 clear.

This PR's `flowFuseTimeAxis_ms` is unchanged by the stack; #34543 renamed
its own same-named timer to `flowPassTimeAxis_ms` (`7c149439c1`) so the two
no longer collide.

## 2026-10-08: squashed after flight test

Head 669172801f -> 71719dd7d4, 7 -> 6 commits on the same base, content identical
(empty diff against the pre-squash head); every commit builds on its own. A comment-only commit folded into the lockout recovery.

- 25b2b7c2b4 SITL: add SIM_FLOW_OFS optical flow rate offset for fault injection
- f7d496a483 AP_OpticalFlow: apply SIM_FLOW_OFS offset to the SITL flow rate
- b6d26583ca SITL: add SIM_FLOW_QUAL optical flow surface quality
- 52a4bba707 AP_OpticalFlow: report SIM_FLOW_QUAL as the SITL surface quality
- 7117c1c5bc AP_NavEKF3: recover velocity from a single-axis optical flow lockout
- 71719dd7d4 autotest: cover optical flow single-axis lockout recovery

## 2026-10-08: Q25v1 flyaways, the reset re-anchored to noise

Two real flights on tester A's MicoAir743v2 quad (Q25v1), SmallFastDrone
`7b0e4dd8`, which carries this PR, MAVLink flow, no GPS, `EK3_FLOW_QMIN=0`.
Both Loiter flyaways are this recovery. Each of three resets stepped EKF
velocity 2.9-3.8 m/s to the velocity **one** 10 ms flow sample implied;
the post-reset velocity is reproduced from `OF` to 0.1-0.25 m/s, while
neighbouring samples scatter 1.3-2.8 m/s (1 sigma). Loiter then leaned
22-27 deg at 1.2-1.9 m against the pilot, and the second flight crashed
in the ACRO recovery.

Every gate this PR has was passed: range fresh, tilt small, `aglKfH`
within 0.1 m of the range finder. The flow sensor was the root condition
(quality ~48, no Y-axis rotation response, no correlation with
IMU-integrated velocity), and with one axis failing the gate routinely
the recovery fired on schedule. `EK3_FLOW_QMIN` is the only guard
against a bad sample and is off by default.

The "re-anchoring to noisy flow" the threshold sweep saw below 300 ms
happens at 500 ms on a noisy enough sensor. Candidate fixes (re-anchor
to a mean or median over the lockout, refuse on high sample scatter,
blend rather than step) are *untested*. Neither log replays
(`LOG_REPLAY=0`); a SITL repro with `SIM_FLOW_RND` near 1.5 rad/s is the
route, and has to be shown to reproduce on the current code first.

Full record: the Q25v1 notes in the private analysis repo
(analysis `0643515`).

### Amended 2026-10-08: Q25v1 log 3 replays

A third Q25v1 flight carries `LOG_REPLAY=1`, and Replay at `7b0e4dd8`
reproduces it exactly (|dV| 0.000 m/s). Five resets, three in Loiter.
One adopted a **frozen** (0, 0) flow output while the vehicle moved at
about 1.8 m/s under full stick, so re-anchoring to a mean or gating on
sample scatter would not have stopped it. `EK3_FLOW_QMIN` 60, 70 or 80
latches at the first lockout (67.437 s) and no reset happens;
`EK3_FLOW_M_NSE=1.0` forms no lockout. Record:
the private analysis repo (analysis `4a2bf1c`).

### Amended 2026-10-08: the Q25v1 sensor works at rest

A disarmed hand tilt test on Q25v1 shows the flow sensor tracking body
rate (X corr 0.96, Y 0.91), with orientation and the 30 ms delay right.
It degrades only in flight (quality ~67 -> ~49, no tracking of
IMU-integrated velocity). So the lockouts that fed this recovery come
from in-flight degradation, not from a misconfigured sensor; cause
untested. Record: analysis `37132bd`.

## 2026-10-11: AP-Review round at 71719dd7d4, fixes

The AP-Review bot's report at `71719dd7d4` (verdict COMMENT) asked for a
rebase over master's `de3f1330c4`, offered `AP_UInt8` for `_flowQualMin`,
and raised the latch carry-over as optional hardening. Triage added two
items from the Q25v1 QMIN flight (below). Fixes on the local branch
`fix/pr-vel-flow-axis-gate` over `71719dd7d4`, not pushed; the main
session squashes and rebases:

- `d4945f5510` fixup! AP_NavEKF3: recover velocity from a single-axis optical flow lockout
- `3507898650` amend! of the same commit's message: drops the leftover
  "say what the low-quality lockout latch stops in XKF7.FVU" subject and
  paragraph, names `XKF7.FVU`, and says the pause and latch clear while
  disarmed instead of "once the EKF reports on ground"
- `53bcddddc3` fixup! autotest: cover optical flow single-axis lockout recovery
- `df60ccfe99` amend! of the autotest message, adding the new leg

| finding | status | by |
|---|---|---|
| L1 conflict with master `de3f1330c4` in `AP_NavEKF3.h` | open, resolution below, for the rebase | main session |
| L2 `AP_UInt8` for `_flowQualMin` (bot, optional) | DISPUTED, kept `AP_Int16` | - |
| L3 latch, ring and pause carried over by a silent sensor | RESOLVED | `d4945f5510`, `53bcddddc3` |
| L4 latch evaluated on a lockout formed on the ground | DEFERRED | - |
| L5 zero-velocity gate shares `prevFlowFuseTime_ms` | DEFERRED | - |
| leftover subject in `7117c1c5bc`'s message | RESOLVED | `3507898650` |

### L3: the clear, and the test that shows it (SITL, tier 2)

`d4945f5510` clears `flowVelResetUnhealthy`, the reset ring and the pause
in `controlFilterModes()` under `if (!motorsArmed)`, right after the
arming-edge block and under `EK3_FEATURE_OPTFLOW_AGL_KF`, the guard the
members are declared under. `motorsArmed` is read from `dal.get_armed()`
two lines above, so the clear cannot run on an armed step, and it runs
before `detectFlight()`, `setAidingMode()` and the step's
`SelectFlowFusion()` (`UpdateFilter()` calls `controlFilterModes()` first).
The clear in `detectOptFlowTakeoff()` is removed; nothing else needed it,
and `AP_NavEKF3_VehicleStatus.cpp` is back to master's text. Derived from
the source.

New leg "Low flow quality: the latch ends with the flight, sensor silent
or not": `EK3_OPTIONS=8`, `EK3_FLOW_QMIN=40`, `SIM_FLOW_QUAL=10`, ALT_HOLD
at 3 m, `SIM_FLOW_OFS_X=1.0` until "flow quality ... too low to recover";
then the offset off and `SIM_FLOW_ENABLE=0`, throttle low, and Copter's
auto-disarm after landing; then `SIM_FLOW_QUAL=51`, `DISARM_DELAY=0`, arm,
`SIM_FLOW_ENABLE=1`, wait up to 30 s for "EKF3 IMU0 started relative
aiding", and require `XKF7.FVU` 0 in every record after that arm.

| tree | result | after the re-arm (core 0) |
|---|---|---|
| fix reverted (`71719dd7d4` EKF code) | FAIL, "Failed to receive text: ekf3 imu0 started relative aiding" | `FVU` 1 in 359 of 359 records, 45.78-84.77 s; no relative aiding |
| fix, before committing (same source) | PASS | `FVU` 0 in 16 of 16; relative aiding 1.04 s after the arm |
| fix at `df60ccfe99` | PASS | `FVU` 0 in 88 of 88; relative aiding 8.45 s after the arm |

The 1.0-8.7 s restart latency over three passing runs is not this PR's
gate: `AID_NONE` to `AID_RELATIVE` also needs `delAngBiasLearned`, which
with compass yaw fused compares all three gyro bias variances with
`sq(radians(0.15 * dtEkfAvg))`, and `XKV2.V12` sat at 1.07-1.12e-9 through
that window, falling slowly. *Derived from the source and the XKV trend,
not isolated.* The wait is 30 s for that reason.

Two earlier cuts of the leg, kept because each misled:

- Left armed on the ground with the default `DISARM_DELAY` (10 s), the
  reverted tree *passed* the relative-aiding wait: Copter auto-disarmed
  9.95 s after the re-arm (58.139 s), a flow sample 28 ms later cleared
  the latch, and aiding restarted at 58.167 s. Only the `FVU` check failed
  it (1 from the re-arm at 48.19 s to the disarm). That run is also the
  plainest measurement of the defect: the latch held for the whole armed
  period and cleared within one flow sample of the disarm. Hence
  `DISARM_DELAY=0` for the re-arm.
- Taking off after the re-arm instead: reverted tree FAIL as intended
  (`FVU` 1 in 175 of 175 over 20.0 s), but with the fix aiding restarted
  8.0 s after the flow came back, too close to the 10 s wait then used.

Other legs at `df60ccfe99`: all pass; repeated-lockout reset
times 35.4 39.5 43.3 47.4 51.4 56.4 59.3 63.5 67.4 72.0 83.3 87.6 91.3
95.3 99.9 s, so the gaps after the first two bursts are 5.0 s and 11.3 s
against pauses of 5 s and 10 s. `flake8 Tools/autotest/arducopter.py`
clean.

**Replay of the Q25v1 QMIN log (tier 1b), fix against fix-reverted, both
built as `tool/Replay` at the fix branch tip.** Replay's own events are
identical: 2 low-quality latches (67.397 s and 140.457 s), 0 resets, 0
deferrals. The outputs are byte-identical up to the first EKF record
after the first disarm (128.56 s); from 128.662 s the replayed core
differs a little after each disarm, because the latch now clears on the
first disarmed step rather than at the next flow sample: `XKF3` velocity
innovations by up to 0.17 m/s (at 155.96 s, after the second disarm),
`XKF5.NI` by up to 5, `XKFA.HAgl` by up to 0.0008 m, and the position
reset `XKF4.OFN/OFE` at the AID_RELATIVE restart after the disarm differs
(1.12/-0.63 m against 2.35/-1.31 m), all while disarmed or just after.
`XKF1` and `XKF7` of the replayed core cannot be read: the output keeps
the flight's (SmallFastDrone) `FMT` records, whose formats differ from
this tree's, so those records desync the reader. A log flown on this
PR's own tree would be needed for velocity.

### L1: the rebase conflict, for the main session

`git merge-tree --write-tree upstream/master fix/pr-vel-flow-axis-gate`
(upstream/master `a04e2c9334`) reports one conflict,
`libraries/AP_NavEKF3/AP_NavEKF3.h`:

```
<<<<<<< upstream/master
    AP_UInt32 _options;              // bit mask of processing options
=======
    AP_Int32 _options;              // bit mask of processing options
    AP_Int16 _flowQualMin;          // flow quality below which a lockout is not recovered by a reset
>>>>>>> fix/pr-vel-flow-axis-gate
```

Resolution: keep master's `AP_UInt32 _options;` and add
`AP_Int16 _flowQualMin;` on the next line. It arises when replaying
`7117c1c5bc`; the fixups apply cleanly. `de3f1330c4` is the only master
commit under `libraries/AP_NavEKF3/` since the merge base, and there is no
`var_info2` index clash (master stops at 11, `FLOW_QMIN` is 13). Not built
here at the resolved tree; the bot reports Copter built and
`EK3_FlowAxisLockoutRecovery` passed with this resolution at
`71719dd7d4`.

### L2: AP_UInt8 for EK3_FLOW_QMIN, rejected

*Derived from the source at upstream/master, not measured.* `AP_UInt8` is
stored as `AP_PARAM_INT8` (`AP_Param.h:1114`, "unsigned types share the
storage type of the signed type"), `AP_Param::set_float()` clamps INT8 to
-128..127 (`AP_Param.cpp:2322-2325`), and `de3f1330c4` says the GCS
representation is unchanged. A GCS write of 128-255 therefore stores 127;
the upper half could only be reached by entering a negative number.
`FLOW_QMIN` is documented 0-255 against sensors whose scale runs to 255,
so it stays `AP_Int16`. Recorded because the suggestion will come back.

### L4 and L5: open follow-ups, not implemented this round

L4, the latch can fire on a lockout that formed while disarmed. In the
Q25v1 QMIN log (below), re-read 2026-10-11: `XKF5.FIY` was already 29.6
rad/s at 134.06 s with `FIX` passing (-0.018 to -0.054), before the arm
at 138.362 s; the latch message is at 140.457 s, `XKF4.SS` bit 10
(`movedSinceArming`) sets at 140.462 s, and NOT_LANDED (`EV` 28) follows
at 140.802 s, 0.34 s later, with `RFND.Dist` 0.03-0.04 m (Stat 4)
throughout. `takeoff_expected` (`XKF4.SS` bit 11) was set 138.46-145.86 s,
so a `!takeoff_expected` gate would have held this one off, but it is
unsafe as a gate: Copter re-asserts it in flight below `TKOFF_GNDEFF_ALT`
(the private analysis repo), and it is
a vehicle opinion the EKF should not lean on. `movedSinceArming` set on
the very step of the latch, so it is no gate either. The #32232 record
predicted this deck-latch exposure (`../32232/README.md:243-247`). A fix
needs a sign that the lockout formed in flight; not designed.

L5, the stationary zero-velocity fusion is skipped while
`prevFlowFuseTime_ms` is under 1 s old
(`AP_NavEKF3_PosVelFusion.cpp:721`, the same line on master), and either
axis passing refreshes that timer (`AP_NavEKF3_OptFlowFusion.cpp:699`), so
on the ground one passing axis lets the other axis's velocity dead-reckon.
Source verified 2026-10-11. That it caused Q25v1's ground runaway between
flights 1 and 2 is UNCONFIRMED; the log has `LOG_REPLAY=1`, so it is
Replay-testable, on a tree whose `XKF1` format matches the flight's.

### Q25v1 QMIN failsafe test (real flight, 2026-10-08)

`Q25 - MicoAir743v2 - QMIN EKF Failsafe Test.bin`, `STAT_BOOTCNT` 44,
SmallFastDrone `7b0e4dd8` (carries this PR), `LOG_REPLAY=1`,
`EK3_FLOW_QMIN` 75, `EK3_OPTIONS` 28. Full record: analysis `bbfb643`,
in the private analysis repo. Quoted, not
re-measured, except the L4 timings above.

- Three flights, `XKF7.FVC` 0 throughout: the quality gate latched where
  log 3's Replay said it would, and no reset fired.
- Flight 1: "flow quality 50 too low to recover" at 67.40 s, stopped
  aiding, and with `FS_EKF_ACTION=2` the EKF failsafe dropped to AltHold
  at 68.36 s with no lean. Loiter was refused for the rest of the flight.
- Flight 2: the latch fired on the ground (L4), so the whole flight had
  no flow position.
- Between flights 1 and 2, disarmed and still, `XKF1.VE` ramped -0.23 to
  -2.17 m/s over 11 s with one flow axis passing (L5).

What it settles for this PR: `EK3_FLOW_QMIN` does what it is for on a real
degraded sensor, at the cost of Loiter until disarm, and it exposes L4.
It cannot show L3: `7b0e4dd8` already cleared the latch on every disarmed
step (see the 2026-10-11 note under the Codex cold read).

Pushed 2026-10-11: `pr-vel-flow-axis-gate` `71719dd7d4` -> `f0804c0644` (force), autosquashed and rebased onto master `00bf6ac82b`; the one conflict, AP_NavEKF3.h, keeps master's `AP_UInt32 _options;` and adds `AP_Int16 _flowQualMin;` after it. The whole-PR diff is unchanged but for that context line. copter and Replay build at all 6 commits; EK3_FlowAxisLockoutRecovery passes at the head. Mechanical gate clean. PR replies drafted, not posted.

Reply to the AP-Review round posted 2026-10-11 (issue comment 6110170245), the text drafted above.

### Note 2026-10-13: unflown fixes squashed into flown commits

The 2026-10-11 push (`f0804c0644`) autosquashed review fixes that change behaviour into commits that had flown: the recovery commit now also clears the latch from controlFilterModes() while disarmed instead of on a flow sample. That breaks the rule now in the root playbook (never squash an unflown behaviour change into a flown commit), so the flight evidence recorded above for those commits covers the code before that push, not this part of it. Not rewritten again, to spare reviewers the churn; the beta carries the change as its own commit (not ported: the beta already clears it on every disarmed step through #32232's `3ebeb38816`, which is the flown behaviour this matches), and flight results on it will be recorded against that commit. From 2026-10-12 review fixes that change behaviour go on top as new commits.

## 2026-10-14: latch release and the range step, from an outdoor flight

Q25v1 flew Loiter outdoors over grass and concrete on the SFD beta at
`6f5d6dc0` (the record is in the private analysis repo).
Two things this PR does went wrong there.

**The car bonnet.** Flying onto a car bonnet, the range fell from 1.41 m
to 0.33 m while the AGL KF was still easing down through 1.03 m. A flow
axis locked out over the shiny surface at quality 75-120, and the
recovery reset velocity to one sample scaled by that 1.03 m: 0.82, 0.37
-> 0.00, 2.31 m/s N, E. Loiter rolled 25 degrees against the phantom
speed and the vehicle hit a wall. `EK3_FLOW_QMIN` could not stop it: the
sample's quality was well above it.

**The latch to disarm.** Over bright concrete the sensor dropped to
quality 0 for 0.6-8.6 s at a time (median 114 otherwise). Twice a lockout
at the edge of a dropout met a sample of quality 2 or 8 and latched flow
out until disarm, though quality was back above 100 within seconds.

Commits on top, pushed 2026-10-14 as `f0804c0644..fa48510515` after an
autosquash of their review fixes (final hashes `0aa635b90f` latch release,
`af5be0a966` range step, `fa48510515` test; the hashes below are the
pre-squash ones; the commits under them have flown):

- `20de7edcea` (with its fixups and amend) the latch lets go once the
  sensor has reported quality at `EK3_FLOW_QMIN` plus 10%, at most 255,
  for 2 s with no gap over 0.5 s. Checked at the top of
  `writeOptFlowMeas()`, ahead of the rate limit, so every sample the
  sensor sends breaks or extends the run: the quality 0 samples a dropout
  gives and samples inside the sensor interval are both discarded before
  buffering. A time, not a count: the first cut's 50 samples is 0.5 s at
  Q25v1's ~100 Hz flow.
- `7d7d00f035` a reset is deferred while the AGL KF height and the latest
  range differ by more than 20% plus 5 cm ("flow recovery deferred, range
  step").
- `4c062624dc` (with its amend) `EK3_FlowAxisLockoutRecovery` legs:
  quality 42 against a minimum of 40 does not release, nor quality
  flickering 0/60 every 0.5 s, a steady 60 does; a bonnet-like range step
  (to 0.5 m) reports "range step", every reset over it is made with the
  heights agreeing (read from the log), and a fresh lockout once the
  range is back is recovered. Each leg fails with its change removed
  (latch: "flow quality recovered" never comes; flicker with the first
  cut's delayed-path count: "latch let go while quality flickered to 0";
  guard: "range step" never comes).

Replay on the beta, before and after (`XKF7` of core 0): the bonnet reset
at 209.07 s is deferred and the later resets at good quality are
unchanged; the latches release 3-12 s after quality returns; log 3 of
8 October loses one of five resets (72.64 s); t4, t1f1 and t2f3 (indoor,
quality 35-59) are identical, their latches clearing only at disarm.

Quick review (Codex cold read, framing-free) on the first cut found four
things, all fixed before any push: quality 0 samples never reached the
delayed-path counter (High), `EK3_FLOW_QMIN` above 232 made release
impossible, the step leg did not require recovery to resume, and the
`FLOW_QMIN` documentation still promised a latch to disarm.

Measured and rejected:

| change | argument for | result |
|---|---|---|
| step leg expecting a reset once the AGL KF settles on the stepped range | proves the deferral is not a permanent block | `SIM_SONAR_OFFSET` moves only the range finder, so with the AGL KF on 0.5 m the flow is scaled six times wrong and the lockout ended on its own on master (no reset in 30 s) while the beta reset at once; replaced by checking every reset's heights in the log and a fresh lockout after the range is restored |
| release when both axes pass with quality above QMIN (the user's first framing) | tests the flow itself | while latched the filter is out of relative aiding and does not fuse flow, so no axis can be seen to pass; the sensor's own quality is what is left |

Second Codex cold read over the whole range: samples inside the sensor
interval returned before the counter (fixed by moving the check above the
rate limit). Then the count was replaced by 2 s, for the rate reason
above. Final Replay (beta, 2026-10-14): latches release 2.6 s and 11.6 s
after they are set on the outdoor log, its third latch no longer forms,
and the indoor logs and log 3 are as reported above. The test passes on
both branches.

## 2026-10-14: the range step judged by speed error

The deferral's 20% plus 5 cm was chosen by hand (the user asked where it
came from; it was not derived or measured). What matters is the speed
error a height difference puts into the reset, |flow rate| x |AGL KF
height - range|, since the reset multiplies the two. `6cd1211161` defers
while that exceeds the flow noise term the reset already uses in its own
variance, `MAX(EK3_FLOW_M_NSE, 0.05)` times the range; `02ebde5653`
checks the step leg's resets in that form. Local, not pushed yet.

Replay on the beta, the 20% version against the speed version: the
bonnet reset deferred in both; the outdoor log's takeoff reset at 160.17
moves to 160.07 (a near-still sample now let through); log 3, t1f1 and
t2f3 identical; t4 gains one deferral with no change to its latches.

| change | argument for | result |
|---|---|---|
| defer while the AGL KF height and the range differ by more than 20% plus 5 cm (`af5be0a966`) | a 20% height error is a 20% speed error | the margin was a guess; it defers a near-still hover that would adopt almost no error and allows 0.12 m (0.4 m/s at 3.4 rad/s) at the bonnet's height; replaced by the speed form |

Quick review of the speed form (Codex cold): the height difference is
vertical while the reset multiplies by the slant range, so the error was
under-counted when tilted; divided by the tilt cosine as the range is
(fixup on `6cd1211161`). Replay of the five logs is unchanged by that.
The flicker leg was found flaky on correct code (1 run in 3):
`set_parameter`'s read-back took 1.5-2 s of sim time, so a "half second"
good phase reached the 2 s release; `41896f2610` uses
`send_set_parameter`, 3 of 3 pass, and a mutant where quality 0 does not
break the run still fails it.

Pushed 2026-10-14 as `fa48510515..55f1220054`: `f004d070f5` the speed
form (tilt fixup folded in), `76a86a0e67` its test check, `55f1220054`
the flicker fix. Description updated.

## 2026-10-15: reset only on a sample the other axis passed

From Q25v1's dim-light indoor flight (beta topup22): a lockout reset taken
during a fast pitch reversal adopted 3 m/s that the filter's own flow
fusion undid within 0.5 s, while Loiter leaned 14-22 deg chasing it. The
flow trailed the sensor's own gyro by about 40 ms in that light (the
sensor gyro is within 2-4 ms of the FC IMU), but compensating with a
delayed gyro in Replay did not remove the reset, so the lag is part of
that sample's error, not all of it. Replayed on six logs: latching on any
sub-QMIN sample in the last 0.5 s lost the four good outdoor resets;
deferring above 1 rad/s needed an arbitrary threshold; resetting from a
100 ms mean left the reset in place; resetting only on a sample the other
axis passed removed it and left the outdoor resets identical. That last
one was taken (`09039b50d6`), with a test leg (`9c00ef9b47`) that holds a
Y offset across an X lockout: a 2.6 m/s forward-speed jump without the
change, 0.15 m/s at most with it, and a per-trial check from the logged
PARM times that the burst started in the 0.2-0.5 s window where only the
gate makes a difference. The bot's text finding (three places still said
the latch lasts the flight) was fixed in the same push. Pushed as
`9c00ef9b47`.

## 2026-10-16: the latch release squashed as flown

Q25v1's dim-light flight on topup22 ran the latch release: it let go 3.9 s
and 40.6 s after it was set, and Loiter came back each time. Squashed:
the release into the base recovery commit, its legs and the flicker fix
into the base test commit, with the mixed test commit split so the range
step leg stays on top. Not squashed, because no flight has run them: the
range step deferral and its speed form (that flight never stepped) and
the other-axis gate (not yet flown). Head `9c00ef9b47` -> `f5509009fb`,
10 commits to 8, identical tree; the squashed base commits build and pass
`EK3_FlowAxisLockoutRecovery` on their own. The beta picks this up at its
next refresh.


## 2026-10-16: AP-Review ACCEPT at 9c00ef9b47, and the latch stores ordered

AP-Review accepted the other-axis gate (5 of 5 mutants fail without it,
8 of 8 passes with it) and corrected its own earlier note: a disarm part
way through a release run left the run start set, and a PX4Flow sample on
its bus thread (multi-core Linux only) landing between the latch's two
stores could release at once. Its suggested fix, clearing the start on
disarm, was taken, but a framing-free Codex read showed it does not close
the race: a sample already past its latch test can write the start just
after the clear. The latch now zeroes the start before it sets the flag,
and the disarm clear stays. That orders the stores; it does not make the
fields thread-safe, as nothing else in writeOptFlowMeas is (takeOffDetected
included), and the commit says so. Pushed as `edb0cc387e`.

## 2026-10-30: the range step deferral flown, squashed

Q25v1's operational flight on SFD `0e2c9772` (topup28, carrying the deferral
and its speed form) printed "EKF3 IMU0 flow recovery deferred, range step"
at 176.89 s, airborne: the line is only sent when the range is current and
the speed-error test says it has not settled, so both commits ran. No reset
followed (`XKF7.FVC` stayed 0). The Q25 runaway on `308a7e73` printed it
again at 123.03 s, in the crash, with resets at 122.4 and 124.0 s.

The other-axis gate ran at three resets (SFD-O4 log57 core 1 941.4 s, the
Q25's two) and changed nothing: a beta Replay with `otherAxisPassed` forced
true is identical on log57, the Q25v1 flight and the Q25 runaway. It stays on
top with the latch store ordering.

Squashed `edb0cc387e` -> `e0e4a38f57` (13 -> 9 commits, empty diff against
the old head): the deferral and speed form into the base recovery commit
`020cdcdced`, their legs into the base test commit `235e2dd016`, messages
merged. Built from the PR head's parent by cherry-pick, so no existing
branch was rewritten; the stale local `pr-vel-flow-axis-gate` (3 local
commits, 2010 behind) is kept as `pr-vel-flow-axis-gate-stale`. #34630
rebuilt on it. Mechanical gate clean.

Pushed 2026-10-30: `edb0cc387e` -> `e0e4a38f57` and #34630 `b081354744` ->
`d402ac272a`, both force with a lease on the old head. PR description
updated: the deferral has flown; the other-axis check still has SITL and
Replay evidence only, three real resets since taken exactly as without it.

## 2026-10-30: SFD-O4 log65, the first lockout resets provoked in flight

log65 (3408138/646) on the beta `52b1d36f` (the deferral and the
other-axis gate carried), flight card item 3: flips in ACRO to 56 m, range
finder good for 25% of 40-157 s, 48% of it over 45 deg of tilt. GPS lane
primary, flow on core 1 throughout (`EK3_SRC_OPTIONS 8`), `EK3_OPTIONS 94`
(bit 6, so no reset statustexts), `EK3_FLOW_QMIN 0`.

Three resets, `XKF7.FVC` 0 -> 3, FVU never set:

| Reset | Range (stat 4) | Tilt | OF.Qual | Core 1 before | GPS | Core 1 after | 1 s later (core 1 / GPS) |
|---|---|---|---|---|---|---|---|
| 63.6 s | 9.8 m | 33 deg | 149 | 4.7 m/s | 18.1 | 18.9 | 15.0 / 14.0 |
| 83.2 s | 9.0 m | 39 deg | 159 | 0.1 m/s | 18.5 | 20.7 | 15.2 / 16.0 |
| 132.5 s | 14.2 m | 44 deg | 126 | 1.7 m/s | 18.9 | 16.1 | 19.4 / 18.6 |

The deferral at 91.9 s ("range stale") held off with core 1 at 12.3 against
GPS 9.8 m/s, and core 1 converged without a reset (14.7 against 13.5 two
seconds later).

What the resets repaired: each pre-reset error followed a re-entry into
relative aiding after a 5 s tilt-gate timeout, which zeroes the velocity
(`../34941/`): drop 51.4 s then reset 63.6 s,
re-entry 82.6 s then 83.2 s, drop 128.2 s then 132.5 s. Drops no reset
followed left core 1 wrong for 8 s or more. On log61 (3408138/639), above
the 15 m range finder, the recovery could not run (no current range, AGL KF
invalid) and core 1 stayed wrong into a Loiter that did not stop. This
recovery is the only thing in the stack that re-anchors a zeroed flow
velocity, and only within range-finder reach.

Flown, not replayed; a Replay without the recovery would show what each
reset saved.

## 2026-11-06: SFD-O4 logs 73 and 78 on topup11

- log73 (2026-11-05, indoor Loiter on a flow sensor reading 0.1-0.5 of the
  real motion): one lockout recovery, core 1 at 175.47 s (`XKF7.FVC` 0 ->
  1). Replay with the beta's `e7d3b3a914` (the PR's `6bbe92baae`, reset
  only on a sample the other axis passed) reverted is identical to the
  as-flown Replay on both cores (no XKF1 difference, the same recovery):
  the check ran and the other axis had passed.
- log78 (four hops): no lockout recovery; "flow recovery deferred, range
  stale" just before two touchdowns, as in October (the squashed commit).

`6bbe92baae` ran on log73 without changing the outcome (it ran once before,
the Q25's ft3 at 130.22 s); it stays as before, your call (B.md).
`c092795b40` cannot fly on this vehicle.

### 2026-11-06: #34630's minors (`707e0e621f` on `r1106/33484-fix`, not pushed)

The stale `aglKfValid` comment in EK3_FlowAxisLockoutRecovery now reads
`aglKf.valid`. The reset's missing yaw term was measured, not added: against
the flow term it scales as (yaw sigma x flow rate / EK3_FLOW_M_NSE)^2, and
the recovery only runs with each flow axis under EK3_FLOW_MAX (2.5 rad/s),
so the 6 m/s at 0.6 m case (10 rad/s) cannot reach it. Replay of an acro
flight with three in-flight resets on its own firmware: yaw sigma 1.4-1.7
deg at 16-21 m/s and 9.5-14 m; the term adds 1-5% to the velocity variance
and moves the flow lane by at most 0.007 m/s; the full Jacobian (tilt, vD,
cross-covariances) gives the same P to 0.01 (m/s)^2 and no better speed
error after the resets. Diagonal-only yaw variance (as calcTiltErrorVariance
uses) under-reads: 0.9-1.2 deg in flight. Threading note answered:
writeOptFlowMeas() already runs unlocked on the PX4Flow bus thread on
master. EK3_FlowAxisLockoutRecovery passes before and after.

Pushed 2026-11-06: `pr-vel-flow-axis-gate` `c092795b40..707e0e621f` (fast-forward). Reply posted: https://github.com/ArduPilot/ardupilot/pull/33484#issuecomment-6690426557

## 2026-11-07: the other-axis gate on the Q25 at topup11, worse on the ground (tier 1b)

Replay of the Q25's topup11 flights (`52ec3c7` 01-06 and 08, and the
second board's `52ec3c77` 05-07) on the as-flown build, against the same
build with `6bbe92baae`'s check removed (`otherAxisPassed || true`).
Flights 01 and 05-08 and the second board's are identical; 02, 03 and 04
differ.

- 03: at touchdown (68.2 s, range 0.02 m) the gate blocked a reset. As
  flown, core 0's horizontal speed then ran from 0.54 to 2.42 m/s on the
  landed vehicle, disarmed from 69.5 s, and its position 10.3 m by
  75.5 s, until the log ends. Without the gate the reset took it to 0.08
  m/s at once, and it held 0.04-0.07 m/s.
- 02: on the ground before takeoff (armed, range 0.03 m) the gate delayed
  a reset by 0.6 s: 0.39 m/s as flown at 17.0 s, against 0.03 without;
  equal from 17.5 s. The later runaway on the ground (40-44 s, to 3.2
  m/s) is the same either way.
- 04: at takeoff (33.3 s, range rising through 0.23 m) a reset is taken
  without the gate. In the hover after, horizontal speed is 0.04-0.29 m/s
  as flown and 0.02-0.22 m/s without; there is no truth in flight to say
  which is right.

With the `ft3` reset of 2026-10-31 (acted, not shown better), the gate
has now acted four times on this airframe: clearly worse once (03) and
slightly worse once (02), both with the vehicle on the ground. SFD-O4
log73 is identical without it (2026-11-06 above). It stays on top of the
PR, unsquashed, and needs a fix or removal; not attempted here.

## 2026-11-10: resets to a sensor that stopped tracking, on a customer quad (tier 1)

A customer quad on the beta `7b00f3b5`: one IMU (so one EKF core), ARK
Flow and its range finder on DroneCAN, compass yaw, no GPS,
`EK3_FLOW_QMIN` 0, `EK3_OPTIONS` 92 (the resets are quiet). Twelve lockout
resets over five flights (`XKF7.FVC`): eight wrong, two right, two
unclear.

- log22 (1245450/49), LOITER at 1.4 m with the sticks centred: the flow
  and the EKF agreed at 2.2-2.6 m/s until 152.01 s. At 152.11 s the
  flow-implied speed fell to 0.2-0.5 m/s in one 0.1 s step, at quality
  87-93, with the pitch unchanged at -7 deg, and the EKF kept 2.6-2.8 m/s
  from the IMU. Five resets (FVC 2 -> 7 at 152.55, 153.15, 153.75, 154.35
  and 154.91 s) each set the velocity to 0.1-0.9 m/s. After each the
  position controller pitched 43-55 deg (TAE 11.6-13.5 m/s^2) and the IMU
  rebuilt 1.5-2.6 m/s within about 0.4 s. "flow vel resets paused 5s"
  came after the fifth, and the pilot disarmed in the air at 155.7 s.
  Quality was no guide: 113 of 141 rotating samples on this flight did not
  track. Also log22 101.79 s: (3.95, -1.59) -> (0.0, -0.1) against about 4
  m/s from the IMU, with the flow agreeing again from 102.35 s.
- log20 (1245450/47) 124.14 s: one all-zero frame at quality 129, after
  2 s of flow over the 4.2 rad/s input cap: 2.48 -> 0.08 m/s while the
  flow read 2.5 m/s.
- log15 (1245450/43) 270.76 s: one extreme sample from a 5 Hz FLOWHOLD
  oscillation, 0.8 s after a yaw reset: 0.1 -> 2.96 m/s, the error
  growing to 5.3 m/s and taking about 5 s to bleed off.
- Right: log22 103.67 s (undid the 101.79 s reset: to (0.80, 3.18)
  against the IMU's (0.24, 3.22)) and log20 115.34 s (a 1.9 m/s error left
  by carrying the vehicle). Unclear: log18 242.44 s (+1.2 m/s towards a
  flow that over-read against the IMU) and log16 285.11 s (at touchdown,
  harmless).

The failure the Q25v1 showed with a frozen (0, 0) output on 2026-10-08,
now on a sensor that reports good quality, so `EK3_FLOW_QMIN` would not
have caught it. Only log20 replays: logs 15 and 22 lost messages or had
holes before arming. From the source, not measured:
`ResetVelocityToFlow()` does not record the step for
`getLastVelNorthEastReset()`, and AC_PosControl compensates only position
resets, so each step lands in the velocity error.

### 2026-11-10: no fix survives the Replay set (tier 1b)

Replayed on the beta's code against logs A, B and C, SFD-O4 logs 7, 65
and 73, the T25's 02, 03, 04 and ft3, and the customer's logs 16 and 20.
The Q25v1's log 3 was not on this machine. Logs 15 and 22 do not replay,
so they were judged from the flown data, on a calibrated sign convention
(rough). On today's code logs 7 and 65 take no resets (three each as
flown): later fixes hold those off.

| Candidate | What separated | Why it failed |
|---|---|---|
| "Who moved": the flow's share of the disagreement since the axis last passed | good 0.1-0.68, bad 0.88-1.11 | real motion a non-tracking sensor misses moves the EKF too: log22's 101.79 s reset reads 0.02 and the burst's follow-ups -0.48 to 0.19 |
| Innovation jump at the onset, in sigmas | good up to 14.8, bad 16.45 | no separation |
| Defer while the gap grows faster than `EK3_ACC_BIAS_LIM` (capped at the 5 s timeout) | removes log20 124.10 and, by the flown estimates, log22 152.55 and log15 | worse on the phantom logs: time with the EKF over 3 m/s off the flow 1.0 -> 1.6 s (A), 1.5 -> 8.0 s (C) |
| The same plus a flow-noise allowance | keeps log20 115.30 | still worse on A (1.0 -> 5.4 s) and C (1.5 -> 4.5 s) |

After a refusal the axis dead-reckons on the IMU: right on log22 (Loiter
would brake), wrong for a phantom, which is why any deferral needs the
5 s cap and still loses on A and C.

Found on the way, not built:
- log20 124.094 s was a null frame: the flow and the sensor's own gyro
  exactly 0.0 at quality 129, during an ARK Flow node dropout. Its
  neighbours read 6.5-6.9 rad/s, over the EKF's fixed 4.2 rad/s input
  cap, so only the corrupt frame reached the EKF. Refusing a reset (or
  dropping the frame in the DroneCAN driver) when every rate is exactly
  zero is certain for that case.
- During log22's leans the raw flow did not respond to about 6 rad/s of
  pitch: a rotation-tracking health check would catch the burst's
  follow-up resets, not the first, which came at a steady attitude.
- `EK3_FLOW_QMIN` cannot separate on this sensor: quality 86-106 while
  tracking, 77-97 while not.
- What turned each reset into a 43-55 deg lean is the position controller
  not absorbing a velocity reset. Recording the step in `velResetNE` with
  no consumer would be unused code; the follow-up is AC_PosControl taking
  velocity resets, outside this PR.

## 2026-11-10: resets on a fresh but wrong range, Q25v1 indoors (tier 1, from the source)

The Q25v1 on the beta `7b00f3b5`, two indoor VALT flights (2818322/188,
replays exactly), its range finder compromised (operator report): out of
range low (0 m) for 98% of flight 1 at 1-4 m up, Good for only 41% of
flight 2, with Good readings of 0.019 m while flying. `EK3_FLOW_QMIN` 60.
Nine lockout resets in the air, none reaching the control (VALT):

- Seven scaled the flow by a near-zero AGL KF height (0.05-0.23 m from the
  0 m and 0.019 m readings): the velocity went to 0.1-0.6 m/s, once
  4.99 -> 0.12 m/s at -12 deg pitch (592.74 s).
- One took 15.28 m/s (507.74 s). The range came back at 507.49 s (6.31 m
  after 20 s at 0), and the AGL KF went from 0.050 m invalid to 6.492 m
  valid in the same 0.1 s log frame as the reset. One flow sample gave
  15.28 m/s where its neighbours implied 2.5-8 m/s; the EKF was back to
  about 7 m/s within 1 s.
- One took 2.50 m/s from 6.84 (615.74 s), also as the range came back
  (4.88 m); unclear.

This is the "fresh range can still be the wrong range" hypothesis above,
now flown. Why the AGL KF did not filter it, from the source:

- After 5 s without a range fusion the AGL KF re-initialises straight to
  the next range sample and is valid at once. `rangeCurrent` counts that
  sample as fresh, and `rangeSettled` compares the AGL KF height with the
  same sample, so they agree by construction: the first range after an
  outage passes every range gate.
- The AGL KF filters the height, not the flow. The reset converts one flow
  sample to a velocity, as in the Q25v1's 2026-10-08 flyaways.
- A sensor returning 0 or 2 cm in flight is believed: a Good 0.019 m is
  fused, and out of range low holds the AGL KF on its floor (#34457's
  known limit).

Also on these flights: the quality latch fired at 582.13 s (quality 57)
and released in the air 2.4 s later. And the Q25 on its second board
outdoors (2818322/51, replays exactly) took one reset in Loiter, right:
entered at about 5 m/s, 1 m up, where `EK3_FLOW_MAX` 2.5 caps the
measurable speed, the reset took 2.18 m/s and the flow agreed after it.
Not fixed.

## 2026-11-11: a restart of the AGL KF confirmed before a reset uses it (tier 1b, tier 2)

The Q25v1's 15.28 m/s reset (above) came in the same 0.1 s log frame as
the AGL KF's restart on the first range after a 20 s outage: after 5 s
without a range fusion the AGL KF restarts from the next sample and is
valid at once, and `rangeCurrent` and `rangeSettled` then compare it with
that same sample. Four ways to give the reset more than a single sample,
prototyped on the beta's code and replayed over 15 logs (logs A, B and C,
SFD-O4 logs 7, 65 and 73 on the flow lane, the Q25's 02, 03, 04, ft3, the
basement flight and the outdoor one on the second board, the Q25v1's
mission flight, and the customer quad's logs 16 and 20):

| Variant | Logs changed | Outcome |
|---|---|---|
| A: confirm an AGL KF restart by 3 range samples in a row within 3 sigma of its innovation, before a reset may use it | 1 of 15 | the 15.28 m/s reset refused; a later reset on that log 0.3 s later (3.0 against 2.2 m/s). The other 14 identical, XKF1 speed, PD and VD |
| The same, but withholding `aglKf.valid` until confirmed | 6 of 15 | every consumer waits: on the Q25's ft3 the height moved by up to 8.0 m, the speed by 11.4 m/s, and 4 of its 10 in-flight resets went |
| B: reset to the median of the last 5 flow samples (at least 3 within 250 ms) | 9 of 15 | log B's 4.5, 2.9 and 2.1 m/s outlier resets became 0.0-0.3 m/s (peak 7.8 -> 5.7 m/s), but log A's peak 4.2 -> 5.1 m/s and ft3's time over 1 m/s of mismatch +8 s; the 3-sample minimum refused the customer quad's null frame and also a right Loiter reset on the Q25's second board |
| B with an agreement check (most samples within 3 sigma of the median) | 9 of 15 | adds only refusals at touchdowns, where the samples disagree by 1.3-2.2 m/s (lever arm and vertical velocity), and the Q25's ground run in 02 gets worse (over 3 m/s 0.9 -> 2.4 s) |

A was taken. None of them catches readings that are wrong but consistent:
the customer quad's stuck sensor, the Q25v1's 2 cm ranges, the 2026-10-08
frozen (0, 0) output.

The fix, `AGLKF_RESTART_CONFIRM_SAMPLES` 3 (three medians in a row span
five raw readings, so no single reading can confirm a restart) and
`aglKfRestartConfirmSigma` 3. A sample that does not agree, or one the
AGL KF's own gate rejects, starts the run again; the recovery is deferred
meanwhile ("flow recovery deferred, range restarted"). The AGL KF and its
other consumers are unchanged. The clean beta build replays identically
to the prototype on all 15 logs.

SITL: a new leg of `EK3_FlowAxisLockoutRecovery` holds the range out of
range past the 5 s timeout, starts the lockout after it (one held
through the outage ends of itself once the flow scales by the main
filter's height: 31.6 -> 39.4 s in the first attempt), and brings the
range back with it pending. With the fix the deferral comes first and
the whole test passes; with `AGLKF_RESTART_CONFIRM_SAMPLES` 0 the reset is
taken on the restart sample and the leg fails. Same on the PR branch and
the beta; the PR branch builds copter, plane and Replay, and copter with
`EK3_FEATURE_OPTFLOW_AGL_KF` 0.

Pushed to the PR 2026-11-11 as `e424f24f58` (AP_NavEKF3) and
`799fb45623` (autotest) on `913c4da2cf`; beta copy `fix1111/33484-beta`
`1749e00d3f` and `0f467e0b73`, for the next topup. #34630, which stacks
on this PR, restacked and pushed the same day as `e4ae3e3f39`.

Quick review (mechanical gate clean, one Codex cold read): no defects in
the EKF change. Its one point, that the test shows the reset waits for a
confirmation but not that it waits for three samples, is left: the leg
checks the failure (a reset on the restart sample), and pinning the count
would tie the test to a tuning constant. The 3 sigma constant's comment
now gives its reason (inside the AGL KF's own 5 sigma gate, so a sample it
fuses but is pulled by does not confirm it; a right sample misses 0.3% of
the time), folded into the AP_NavEKF3 commit on both branches.

## 2026-11-11: on the SFD beta as refresh14 topup2, and a fleet replay

The restart confirmation is on the beta (`c3c24b9c7f`, test
`cb143684fa`). Replay of every replayable log from one tester's fleet,
284 of them from 4.6.3 to the beta `7b00f3b5`, through the beta before and
after it: two differ. The Q25v1's 15.3 m/s reset is refused. An older
quad on an earlier SFD 4.7.2 build, AGL KF on, defers two resets by 0.3 s
on the ground before takeoff, after its range had been out 5 s; both
builds then reset to about 0, but one more ground reset at 0.05 m follows
and makes the burst five within 20 s, so the pauses run 20 s and 40 s
where they ran 5 s and 10 s. The core that flew then spends 38.0 s
instead of 24.7 s over 1 m/s of flow mismatch, the other 19.5 s instead
of 34.7 s; it flew VALT, so nothing reached the control. The confirmation
made no wrong call there: ground resets at the floor count towards the
burst pause, which is this PR's pause, not the new check.

Found on the way: Replay does not follow a bootstrap reset.
`NavEKF3::InitialiseFilterBootstrap()` (#32202) logs no DAL event, so an
EKF_RESET switch or a pending arm's reset re-initialises the cores in
flight but not in Replay, which carries on from the state the reset
discarded; 23 of the 284 logs have one. Upstream master has the same gap.

## 2026-11-11: copies of one held range reading no longer confirm a restart (`fix1111/33484-final`, 2 commits on `799fb45623`)

AP-Review (COMMENT at `799fb45623`) found that the restart confirmation
counts the EKF's range polls, not readings. Confirmed: readRangeFinder()
stores sensor->distance() at every ~52 ms poll while the status is Good,
and the MAVLink, DroneCAN, MSP and Lua backends report a reading as Good
for 500 ms (serial 200 ms, BLPing 1 s, NMEA 3 s). In SITL one
DISTANCE_SENSOR after an outage restarted the AGL KF and a reset followed
320 ms later, inside the hold. Both test vehicles' range finders hold for
500 ms (SFD-O4 DroneCAN, Q25 MAVLink).

The bot's first suggestion, the backend's reading time through the DAL,
changes the RRNI log format, so no earlier log would replay; not taken.
The rounds:

1. Count a sample only when its range differs from its sensor's last
   counted one. SITL's analog range finder reads one quantised value at a
   steady hover, so the outage leg's restart never confirmed before its
   lockout ended by itself: a repeated value now counts after 1.5 s, half
   NMEA's 3 s (chosen over 1 s and 0.6 s; a steady range confirms in about
   4.5 s).
2. Codex cold read: the range compared had been corrected in place for the
   sensor's position offset, which moves with attitude, so with a
   horizontal RNGFNDx_POS a held reading's copies count. The comparison
   moved to readRangeFinder(), before the correction, as a flag in the
   range sample (it fits in the padding); the test's MAVLink range finder
   sits 10 cm forward.
3. A per-poll comparison (did this poll read what the last did) flags a
   stale median as new: polls A, A, B give median A on a new poll, which
   with NMEA's hold lets one reading confirm (Codex). The final compares
   each sample's median with its sensor's previous median. A median that
   stays put while new readings arrive counts as a repeat, which only
   delays.
4. Codex cold read: a repeated sample that disagreed was ignored instead
   of restarting the run. Any disagreement now restarts it, and every
   restart of the run (the restart, an outlier, a disagreement) also
   restarts each sensor's spacing (StartAglKfConfirmRun()).
5. Codex: the leg covered only a 500 ms hold, so a 1 s guard would pass
   it. It now resends the one reading for 3.5 s.

Evidence:

- The leg fails on `799fb45623` (reset 320 ms after the reading), on the
  round 1 version with the 10 cm offset, and with the guard at 1 s; it
  passes at 1.5 s, the copies lasting 3.48 s after the restart.
- EK3_FlowAxisLockoutRecovery passes; the outage leg's reset now comes 3
  to 5 s after its restart, from the steady analog reading. On the beta
  the 16 AGL KF and flow tests pass too.
- Replay through the SFD beta of the two fleet logs that reach a restart
  confirmation, a Q25v1 flight and an older quad's: the flown cores'
  output is bit-identical. On the older quad's log Replay's extra IMU0
  core takes its first reset 80 ms later, then drifts apart.
- The new leg's log, with LOG_REPLAY on for one run, replays exactly from
  arming on. Before arming (3.5-15.7 s) it mismatches, and so does a log
  from this test that never reaches the new code: a setup artifact.
- Quick review: mechanical gate clean; the last Codex cold read APPROVE
  with no findings.
- Not covered by a test: a repeated sample that disagrees restarting the
  run. Not exercised: NMEA and BLPing backends, two downward range
  finders.

## 2026-11-11 (later): the range finder's own reading time instead (`fix1111/33484-rdt5`, 4 commits on `799fb45623`)

The repeat-and-timer design above is superseded. The range finder backends
already record when each reading arrives (`last_reading_ms`, set on
receipt by MAVLink, MSP, Lua and DroneCAN and by the serial and CAN bases
on a parsed reading), and the earlier objection to passing it through the
DAL was wrong: Replay copies the shorter of the logged and compiled record
and zero-fills the rest (master since `9610cb59b7`, the 4.7 beta's
MSG_CREATE too). Following the EKF3 playbook's rule against growing a DAL
struct, it goes in a new message beside RRNI, RRNJ, appended so no other
DAL message moves.

- `a657016f05` AP_DAL: RRNJ (LU, I), written when it changes and at log
  start; `have_reading_time(instance)`, true in flight and in Replay once
  the log gives that sensor's RRNJ. Per sensor, after Codex noted a global
  flag would trust a sensor whose RRNJ never came.
- `74c4f4802b` Replay: the RRNJ handler.
- `daaca832c4` AP_NavEKF3: each stored sample keeps its reading time; a
  median whose reading one of the sensor's last two samples was is
  repeated (a reading stays in the median's window for three samples, so
  comparing with the previous sample alone let A, B, A count A twice,
  Codex). A repeated sample that agrees does not count; any disagreement
  restarts the run. No timer, so a steady range confirms at its reading
  rate: the outage leg's reset comes 0.6 s after its restart, not 3-5 s.
- `b135aa93fd` autotest: one DISTANCE_SENSOR, not resent. Resending it is
  new readings with the same value, which rightly count, so the 3.5 s
  resend of the timer version failed against this design.

Evidence:

- The leg fails without the EKF commit; the lockout test and Copter.Replay
  pass.
- Replay of the leg's log (LOG_REPLAY on for one run) matches the flight
  from arming on; with the RRNJ handler disabled it departs at 37.54 s,
  just after the held reading restarted the AGL KF. The pre-arm window
  mismatches as before.
- The two fleet logs that reach a restart confirmation have no RRNJ and
  replay through the SFD beta bit-identical on every core, messages
  included.
- Quick review: gates clean; the last Codex cold read APPROVE, no
  findings. Its minor that the test never replays a log is left: a Replay
  case would need the full flow, outage and lockout setup, whose SITL logs
  mismatch before arming for reasons older than this PR.
- Copter.Replay failed three times locally with "Did not get
  GLOBAL_POSITION_INT" in its GPS case, on this branch, the #34630 restack
  and #34630's pushed head alike, each time while a Codex review ran on
  the machine; it passes with nothing else running, and CI's copter shards
  pass on #34630.
- A backend that stamps every update (analog, PWM, SITL, Benewake TFS20L)
  makes every sample new, as before. A backend that never stamps one would
  make every sample a repeat and defer recovery after an outage; none
  does.

## 2026-11-12: SFD-O4 logs 89-90, outdoors on topup6 and refresh15 (tier 1)

log89 (3408138/707) on `56d1905e` (topup6's code) and log90
(3408138/711) on refresh15 `c42bd1fb`. The flow lane is core 1 beside a
GPS lane (`EK3_SRC_OPTIONS` 8), `EK3_FLOW_QMIN` 40. Both replay to float
rounding through their own builds, RRNJ included.

- Two lockout resets, both on core 1 at a log89 touchdown as the range
  went out of range low (368.8 and 700.6 s), each moving the velocity
  about 0.1 m/s; the first was on the primary lane, landing on flow. None
  in the air over 64 s of Loiter on the flow lane (to 6.4 m/s) and 252 s
  of ACRO across the two logs.
- "Flow recovery deferred, range stale" six times: two at log89
  touchdowns, one in its acro and three in log90's acro. No "range
  restarted" or "range step", so neither topup2's confirmation nor
  topup6's held-reading rule was reached.
- No quality latch (XKF7.FVU 0 on both logs).

## 2026-11-12: five hand tosses into VALT, the lockout resets that set the velocity (tier 1)

log13 (3408138/71), SFD refresh15 (`66fe7b62`), a TBS_LUCID_H7 quad
thrown five times with THROW_SRC_INI 3 (no aiding while waiting) and
THROW_SRC_SET 2 (flow). Each switch to flow started relative aiding at
about zero horizontal velocity while the toss carried 3-6 m/s, so one
axis locked out. Six resets per core (XKF7.FVC 0 -> 6), one after each
throw and one at a landing, took the velocity error against GPS from
3.5-6.2 m/s to under 0.8 m/s, 0.5-2.8 s after the switch. On throws 2-4
"flow recovery deferred, range step" held the reset back 1-2 s: the AGL
KF was still 1.1 m below the range finder after the tumble (throw 4),
having had no-data and long-range samples while the vehicle spun. Not
A/B'd. No "range restarted".

## 2026-11-12: SFD-O4 log94 on topup1, and the throw quad's log14 (tier 1, 1b)

log94 (3408138/718), build `bcdd627e` (topup1's code, `bf7a3947f8`).
topup1's velocity set at an in-flight start of flow aiding did not run:
core 1 entered relative aiding on the ground at 2.2 s and stayed in it to
the end (XKF4.AID). XKF7.FVC's one step (core 1, 0 to 1 at 208.0 s) is a
lockout reset at touchdown as the range went out of range low, moving the
velocity about 0.1 m/s, as on log89. "Flow recovery deferred, range
stale" four times in 145 s of ACRO to 24 m and 22.4 m/s, three with the
range reading 10-11 m and one at 15.3 m, no reset. topup1's Replay
reproduces the flight to float rounding (position 7.6 um, velocity 1e-6
m/s; aiding, status and FVC identical) and refresh15's gives
bit-identical EKF output. The flow lane ran a median 1.40 m/s off the GPS
lane in acro (p95 3.8, max 6.4) at a median 14.2 m/s, against log90's
0.68 (2.4, 3.2) at up to 17.9 m/s; with identical Replays that is the
flight, not topup1.

log14 (3408138/74), the throw quad on refresh15 with log13's settings
plus `EK3_SRC3_YAW` 1 and `EK3_RNG_USE_HGT` 24, is the baseline for
topup1's change on that vehicle. XKF7.FVC went 0 to 6 on core 0 and 0 to
7 on core 1: a reset 0.55-2.5 s after the switch on throws 2-5, none
after throws 1 and 6, one at each landing. "Flow recovery deferred, range
step" after throws 2 and 5, "range stale" once at a landing.

## 2026-11-12: logs 15-16 on topup1, the init at aiding start, and the dead reckoned fall back (tier 1, 1b)

log15 (3408138/78) and log16 (3408138/81), the throw quad on topup1's
code (`4da1f0c1`), nine tosses onto the flow set. Both replay to float
rounding through topup1's Replay.

- The velocity init ran on every throw whose EKF started flow aiding
  from none (XKF7.FVC +1 each): 3.6-7.1 m/s out at the switch, 0.6-2.0
  m/s within 0.1-0.7 s; 1 s after the switch 0.19-1.68 m/s against
  1.71-6.82 in refresh15's Replay (log15 throws 2-6), 0.91 against 5.40
  (log16 throw 1).
- It did not run on log15's first throw. Armed 11.5 s before the throw
  after a GPS flight, the EKF was still in absolute aiding, dead
  reckoning, with velTimeout set from 6.4 s after arming (XKF4.TS bit
  1); when the flow first fused it fell back to relative aiding keeping
  that velocity, 2-6 m/s out. log16's first throw came 14.5 s after
  arming, 0.2 s after the EKF stopped aiding, so its init ran.
- The cause was the dead reckoning, not the init. Held still in the hand
  after arming on THROW_SRC_INI's set, which has nothing horizontal, the
  EKF's velocity was over 1 m/s out 4-7 s after arming and 5-9 m/s out by
  12-13 s on both first throws (GPS under 0.25 m/s); on log16's the 15 s
  timeout fell at the release, zeroing an 11 m/s velocity and stepping
  the height about 5 m up and back. A first fix, the init on the fall
  back from dead reckoning with a wait for yaw under 0.75 rad/s, cleaned
  up after it and was reverted within topup2. What topup2 keeps: a
  source set with nothing to measure the horizontal position or velocity
  ends absolute or relative aiding at once, unless air data dead
  reckoning is in use, so every throw starts from no aiding and the init
  runs as on the other eight. Replay against topup1: 352 of 355 fleet
  logs unchanged; logs 13-14 within 0.1 m/s at their throws; log15's
  first throw has no position until the flow starts, then under 1 m/s
  from 2.17 s after the switch against 4.17. EK3_NoHorizontalSourceStopsAiding:
  "stopped aiding" within 2 s of the switch, 15 s without the change.
- The init interacts with the range finder height switch. On log15's
  throw 3 the init set the true 5.8 m/s, `EK3_RNG_USE_SPD` 4 then
  dropped the range finder, and the height reset to a baro 3 m high
  (+2.9 m). refresh15's Replay switched later, towards the range finder,
  on the same throw. Replay with the gate at 10 m/s, or the range finder
  as the flow set's height source, has no jump.


## 2026-11-12: topup1 and topup2's EKF changes leave this branch for #35146 and #35147

Neither change goes onto #33484, by decision.

- The flow velocity set at an in-flight start of relative aiding
  (`68c62facbf`, `dc7b9c66f2`) becomes #35147, stacked on #34630,
  branch `pr-ekf3-flow-vel-aiding-start` (`fd2a96d8f8`, ten commits),
  as it uses #33484's recovery and #34630's quiet option. The refactor
  was rewritten for master's two-state AGL KF, behaviour-neutral by
  inspection; `59f27f252d`'s unused split was dropped. Three review
  rounds added five unflown fixes on top: the set's sample is not fused
  again, a pending set is dropped once ordinary fusion passes both axes
  (judged by age, as the start time is the previous update's), a stale
  restart request is dropped, the requested restart is waited for, and
  no set is made from the zero flow before takeoff. SITL:
  `EK3_FlowVelocityAtAidingStart` 0.11-0.22 m/s out at 0.3 s with the
  AGL KF option, 3.5-3.6 m/s without; its late set and ground legs fail
  without their changes (the ground leg 2 of 2).
- The stop of aiding on a source set with no horizontal source
  (`75a0d0e5a2`, `7f7108a9ef`) becomes #35146, a standalone PR on master,
  branch `pr-ekf3-no-horiz-source` (`f7dc1426d7`). Review found that it
  stopped planes dead reckoning on synthetic airspeed and QuadPlanes
  through an assist; absolute aiding now carries on while the wind
  states are estimated or air data was fused in the last 7 s. SITL:
  the copter stops at the switch from absolute and relative aiding
  (master 14.97 s and 4.96 s); a plane with ARSPD_USE 0 keeps dead
  reckoning (stopped 20 ms after the switch without the exemption).

## 2026-11-13: the restart confirmation flew, the other-axis gate again (tier 1b)

The AGL KF restart confirmation (`e424f24f58`) printed "flow recovery
deferred, range restarted" on the throw quad's logs 15, 16 and 17, and
acted silently on 18 and 19, where it held #35147's set at aiding
start. Over nine throws it held the first step 0.16-0.48 s, and over the
next 2 s the step was closer to GPS on 9 core-throws, further on 3 and
the same on 4. On log18 it held the set 0.28 s with both cores 8-9 m/s
out, and the set then taken was worse (1.29 against 1.14 m/s on core 0,
0.58 against 0.31 on core 1): part of that flight's slow core 0.

The other-axis gate (`e43b52a0e3`) acted on logs 13 and 14, neutral to
slightly worse (peaks 3.6 against 2.2 m/s, 0.93 against 0.30): six
actions on two airframes now, none shown better. `daaca832c4` flew on
logs 15-16, two cases better, two worse, one the same. Nothing folded:
the confirmation stays its own commit until the gate is settled, and a
test comment (`913c4da2cf` into `8dabcc9dfc`) waits for the next
restack, as it would move #34630 and #35147.

## 2026-11-14: REPLAY-1 and RRNJ (not acted on)

`aap` 1.7.71 confirms REPLAY-1: new replay data extends the message it
travels with, with explicit `unused` bytes for alignment, now that Replay
copies only what a record carries and zero-fills the rest (master
`9610cb59b7`, SFD `c0f7f576e7`). It reverses the EKF3 playbook rule RRNJ
followed (2026-11-11 above), and the earlier objection that growing RRNI
means "no earlier log would replay" no longer holds on either line. Under
it the reading time is one `unused` byte and a `uint32_t` at the end of
RRNI (offsets 19 and 20, format `ffffBBBBI`), written with the distance it
belongs to, and an older log replays it as 0, so `have_reading_time()`
would key on a non-zero time rather than on an RRNJ having arrived. Beta
logs from topup6 on carry RRNJ; a Replay built after such a change would
ignore it and count every sample, as a Replay from before topup6 does now.
Whether to rework it before review is undecided.

## 2026-11-15: a forward-axis lockout that left the EKF's pitch 13 deg wrong (tier 1, 1b)

The customer quad of 2026-11-10 (one IMU, ARK Flow on DroneCAN, compass
yaw, no GPS), now on the beta `b81f2132`, log ddp3-d2 (1245450/144), in
VALT at 1-4 m. Replayed on the flown build as a comparison: it leaves
the flight at the moment that matters, so it is not a reproduction.

- At 560.5 s the forward axis locked out (`XKF5.FIY` -2000 to -23000
  until 592 s) while the lateral one kept passing (`FIX` mostly within a
  few hundred), so the shared `prevFlowFuseTime_ms` stayed fresh and the
  `tiltDriftTimeMax_ms` fallback never fired, as "The conclusion and
  why" describes. The resets were in their back-off: 10 s from a burst
  at 557.89 s, then 20 s from one at 571.27 s.
- New here: the unaided axis dead-reckoned on a pitch error, not on
  accel bias. Both the flight's EKF and the replayed one learned a pitch
  gyro bias (`XKF1.GY`) rising from 0.18 to 0.33 deg/s while flow was
  rejected on and off at 540-558 s. The flight's kept 0.34-0.42 deg/s to
  the end; the replayed one, which took flow back at 561 s, came down to
  0.10. The flight's pitch drifted 12.8 deg. At rest after landing the
  accelerometers read pitch 0.2 deg, the flight's EKF -13.2 and the
  replayed one -2.0, and the flight's own check said "PreArm: AHRS: DCM
  Roll/Pitch inconsistent 10 deg". Roll, on the axis still fusing,
  stayed right: 6.3 against the accelerometers' 6.0 deg.
- The velocity followed the tilt: north 2 m/s at 560 s, 6 at 565 s, 30
  at 585 s (1.66 m/s/s, g sin 9.6 deg), while the flow measured 0.0-0.6
  m/s forward. The burst at 571.27 s set the velocity right (2.62
  against the replay's 2.67 m/s north) and it ran off again at once. A
  velocity reset does not touch the tilt, so with the tilt wrong a reset
  buys under a second: like a wrong height (above), a wrong tilt is a
  case this recovery cannot fix. "Stopped aiding" at 588.6 s reset the
  velocity again; what triggered it was not checked.
- What it did to the flight: the pilot switched to Loiter at 566.56 s.
  Loiter took its target from the phantom velocity (`PSCN.TVN` 5.3-5.9
  m/s), asked for up to 17.6 m/s/s and pitched +21 to -43 deg in 2 s,
  this PR's original symptom. Back in VALT at 568.81 s the pilot held
  about 12 deg of forward stick to the landing against the EKF's tilt.
- The other-axis gate did not act: the lateral axis was passing, so the
  resets it allows were taken. This flight says nothing about that open
  question.
- No A/B. The log starts mid-session (417.4 s) and the replayed core,
  within 0.1 m/s and 0.5 deg of the flight's to 559.5 s, passed flow at
  560.0 s with a test ratio of 0.95 where the flight's failed at 2.08.
  The flown build, the beta `638a36cf40` and refresh17 `5cf17b05de`
  replay it identically (within 0.01 m/s), all down the replay's path,
  so none shows how a change would handle the flight's.
- The fallback's blindness to a single-axis lockout is derived from the
  flown source (`AP_NavEKF3_OptFlowFusion.cpp:859`,
  `AP_NavEKF3_Control.cpp:416` at `b81f2132`), not measured. The quad's
  front-motor vibration clips its accelerometer about 2700 times a
  minute; whether that pushed the flow to the gate is not measured. Not
  attempted: a tilt-drift fallback per axis, or a recovery that also
  constrains tilt.

## 2026-11-18: rebased onto master with #35077, pushed `6f0dd1ecfc`

#35077 (FLOW_ALT_MIN) merged 2026-11-15 and this PR's recovery commit
sits beside its lines. Rebased onto master `ad3f9dd6c3` (2026-11-17,
carries #35077, not #35105), force-pushed `b135aa93fd...6f0dd1ecfc`,
2026-11-18 09:40Z, with #34630, #35147 and #34941. `git range-diff`: 12
of 14 commits identical; the recovery commit (`66e500f3cc`) and its test
(`0308a831bb`) changed in context only - #35077's `altMin` field beside
`quality` in `of_elements`, its `flowRngBelowAltMin` return beside this
PR's latch check in `readyToUseOptFlow()`, and the test list around
master's new `OpticalFlowFocusAlt`. No code of this PR changed.

AP-Review round 17 at `6f0dd1ecfc`, COMMENT, two minors, both still open
from earlier rounds: a constant-distance AGL KF restart is never
confirmed at a long fusion horizon (count at fusion time by reading
time), and the quality-latch fields shared with the PX4Flow bus thread
(no change asked here; #34783 moves PX4Flow to the main loop).

New on #34630's round at the same rebase, and it lands in this PR's
code: after a dip below FLOW_ALT_MIN both axes' `flowFuseTimeAxis_ms`
are stale, so the first sample that fails one axis resets the velocity
at once, without the 500 ms persistence, just as the sensor regains
focus. The bot's fix: refresh both timers while `flowRngBelowAltMin`
holds; it says the lockout and focus-altitude tests still pass with it.
Not examined here yet. It is an interaction with #35077 that neither PR
had alone.

Triage: Tools/SFD `PR_STATUS.md`, 2026-11-19.

## 2026-11-19: the FLOW_ALT_MIN dip fixed, local `sq/33484-1119` (`8316113fbb`), pushed 2026-11-19

Two commits on `6f0dd1ecfc`:

- `01c06ee980` AP_NavEKF3: while `flowRngBelowAltMin` holds, both
  `flowFuseTimeAxis_ms` are set to now, so a lockout after the dip is
  judged from the samples taken after it.
- `8316113fbb` autotest: a new leg of EK3_FlowAxisLockoutRecovery raises
  FLOW_ALT_MIN to 10 m over a 3 m hover for 1.5 s, with `SIM_FLOW_OFS_X`
  1.0 put on during it, then sets it back to 0; from PARM and XKF7.FVC
  it checks the dip lasted at least 1 s, no reset came during it, and
  the reset after the return came 0.4-1.0 s after it.

SITL (tier 2), the leg alone in a temporary copy of the test, binaries
md5-checked:

| | reset after the return above FLOW_ALT_MIN |
|---|---|
| without `01c06ee980` | 0.10, 0.11, 0.12 s (3 of 3 fail) |
| with it | 0.50, 0.51, 0.57 s (3 of 3 pass) |

The whole test with the leg: 0.53-0.62 s over six runs at this head and
at #35147's, all pass; OpticalFlowFocusAlt, OpticalFlow and
OpticalFlowLimits pass. Inert while FLOW_ALT_MIN is 0 and on logs
recorded before FLOW_ALT_MIN existed, so no Replay was run (derived
from the source).

`/pr-review --quick`: gate clean (notes: subject length, now 63 chars).
Codex cold read, first round: the leg did not check the dip's length or
bound the delay above (both taken). Audit of the bot's finding: CLOSED.

Open, for a decision, found by the cold read and confirmed in the source
(not measured): the same stale-timer reset follows any gap in which
neither axis is tested. `writeOptFlowMeas()` drops samples with quality
0 or a rate over 4.2 rad/s before fusion, so a dropout of more than
500 ms, at any height, followed by a sample that passes one axis and
fails the other, resets at once. The flow tilt gate's gaps are the same
shape, and its resets were the 2026-09-09 misfires. A gap-length rule
(restart both timers after any gap with no tested sample) would cover
all three, but changes reset timing the flights measured, so it needs a
Replay sweep first.

Seen while A/B-ing, not caused by this change: the repeated-lockouts
subtest failed "no XKF1 either side of the reset" twice in two runs on
the without-fix build, a reset falling within 50 ms of the disarm that
ends the log; it passed in every other run. FLOW_ALT_MIN is 0 there, so
the fix cannot reach it. A race in the subtest.

## 2026-11-19 (later): a Replay sweep of the stale-timer family (tier 1b)

The question left open above: should any gap in which neither flow axis
is tested (a dropout, the tilt check, the focus floor) restart the axis
timers, as the FLOW_ALT_MIN fix does for the floor? Two prototypes on
the SFD beta (4.7.3-beta1, `a0df5b5760`), each against the beta itself,
over the 423 cached replayable logs (`--force-ekf3`):

- General rule: on the first sample tested after more than 250 ms with
  none, both timers restart. Covers all three gaps.
- Floor only: the timers restart while the beta's FLOW_HGT_MIN floor
  holds the flow off in flight, the beta's analogue of `01c06ee980`.

| | general rule | floor only |
|---|---|---|
| logs identical | 363 | 385 |
| changed, messages only | 38 | 22 |
| changed, state | 22 | 16 |
| flow more than 1 m/s from the state, over the changed logs | 9323.7 s, 9324.0 s | 4781.9 s, 4795.6 s |

The largest moves, general rule: a customer quad's two flights +8.3 and
+8.9 s of flow away from the state (one of them the forward-axis lockout
flight above), a 2.5-inch quad's flight -18.5 s, a 4-inch quad's flight
+4.3 s on one core and -10.9 s on the other. Floor only: the same 2.5-inch
flight -13.5 s, the 4-inch quad's flights +1.8/+7.6 s and +6.7/+5.4 s;
neither customer flight moves, so those came from dropout and tilt gaps.

Against GPS, where a log has it (three changed logs under the general
rule, one under the floor rule), nothing measurable: velocity error p95
10.84 to 10.94 m/s on one flow lane, 0.78 to 0.76 m/s on another, the
third identical.

The flow-to-state measure leans towards earlier resets by construction,
since a reset makes the state agree with the flow, so it cannot say
whether holding a reset back is right; only the GPS logs can, and they
show nothing either way.

Not adopted: the general rule changes 22 flown flights' estimates for
no measured gain. The FLOW_ALT_MIN fix stays as pushed: its floor
analogue moves 16 flights, none measurably against GPS, and it keeps the
500 ms persistence the lockout is defined by. Prototype diffs and runs
are not kept here (real-flight output).

## 2026-11-19 (later): restacked onto master with #35105, pushed `8ed697cba1`

With #35147's restack (that record): cherry-picked onto master
`321896137f`, every commit `=` in `git range-diff`; force-pushed
`8316113fbb...8ed697cba1`. The stack's tests pass at #35147's head and at #33484's
own (tier 2). Nothing of this PR changed.

## 2026-11-20: AP-Review round 19 fixed, pushed `14460238b3`

Rebased onto master `c69185e3ed` (`57f6aff566`), then three fixes:

- `4819fd4eff` restarts both axis timers on a sample either axis could pass
  (inside EK3_FLOW_MAX on both) more than half a lockout after the last. It
  covers a dropout, a tilt spell, a FLOW_ALT_MIN dip and fast flow, and
  replaces the dip's own restart. Half a lockout keeps at least half of one
  tested and clears the 200 ms one dropped sample leaves at 10 Hz. The
  first version (200 ms, any `really_fuse` sample) missed the fast-flow
  spell; a cold read caught it.
- `14ea671178` also requires a range sample that was not a copy to have
  reached the fusion horizon within 500 ms (`rngNewReadingTime_ms`, set
  at `storedRange.recall`). SITL backends hold a reading no longer than
  that, so only the bot's extracted-code harness shows the held case.
- `14460238b3` takes a steady range's reading time from the newest sample
  when it equals the median. Mirroring the median code over 58 samples:
  a steady range read afresh counted 38 copies before, 0 after.

SITL A/B (`bf8f1593b7` runs the spell leg for dip, dropout and fast
flow): reset 0.07 s after a dropout with the pushed code, 0.12 s after a
fast-flow spell with the first fix, 0.54-0.79 s with the final one.
Fleet Replay (master-based, #35306 and the landed-flag rebuild patched
in, 423 logs): 60 change; flow more than 1 m/s out 5194 -> 5191 s (11
cores lower, 8 higher); GPS p95 summed +0.3 m/s (largest +0.63 on a lane
already at 13 m/s); deferred recoveries 292 -> 205.

Left as a trade-off: a range finder slower than about 2 Hz reads stale
part of the time. Replied with the agent label (issuecomment-7051120330).

### Superseded 2026-11-23 in its log count

The 423 files of that fleet Replay are 381 distinct logs: 40 flights sit
in the cache under two or three names, so its counts and sums take them
more than once. The numbers stay as measured; re-run on the distinct logs
before citing them.

## 2026-11-23: the both-axes leg's flake fixed, pushed `255fe24724`

One autotest commit on `14460238b3`, no library change. The leg clears the
X offset before disarming, which is a new lockout on the axis the last
reset anchored to it, and that reset can fall as the vehicle disarms with
no XKF1 after it: the leg failed 3 runs in 24. It now checks only the
resets before the offset is cleared. EK3_FlowAxisLockoutRecovery 24 of 24
at this head (tier 2). CI on this head had not finished when this was written.

## 2026-11-23 (later): AP-Review ACCEPT at `255fe24724`

Round 25 accepts the head with the both-axes leg fix.

## 2026-11-27: rebased onto master after #34941 merged

Merged #34941 (2026-11-26) rewrote the AID_RELATIVE flow timeout so time
the tilt check withheld flow does not count, and added its members beside
`prevFlowFuseTime_ms`. The first lockout commit conflicted in Control.cpp,
OptFlowFusion.cpp, core.cpp and core.h. Master's timeout is kept and this
PR's `flowFusionTimeout |= flowVelResetUnhealthy` follows it, as on the
SFD beta; the rest is additive, master's lines first. The PR's net added
and removed lines match the old head's, file by file.

#34630, #35147, #35307 and #35312 restacked on the new head with no
conflict. SITL (tier 2): Copter builds at every head;
EK3_FlowAxisLockoutRecovery and OpticalFlowTiltNoTimeout pass here, and at
#35312's head EK3_FlowAxisLockoutRecovery, OSDEKFLanes,
EK3_FlowVelocityAtAidingStart and #34941's three tilt tests. Pushed
`255fe24724` -> `2d41aa6397` (force).

## 2026-12-05: the restart after a spell flown, SFD-O4 log114 (tier 1b)

A GPS acro with the flow lane on core 1, 38 % of it past 45 deg of tilt,
on the SFD beta at `69aede6522`. Replay without `14b992c7ca` (with
`3eca060946`'s dip-only restart in its place, or with neither) detects
three more lockouts after tilt spells, each "flow recovery deferred, range
stale" above the range finder; no state differs, as each would have been
deferred. So the spell restart acted and removed three false lockouts;
`3eca060946` and `14b992c7ca` can fold into `3838e6a196`, and their tests
into `59cdee1b11`, at the next restack of #34630, #35147, #35307 and
#35312. `3e9dde14e1` and `8bc7c75b9e` ran with no difference.

## 2026-12-07: the restarts flown on log114 folded, stack pushed

Both restarts flew on SFD-O4 log114 (above), so on 2026-12-05 they were
folded into the recovery commit and their legs and the comment fix into
the test commits, 23 commits -> 19:

- `3838e6a196` with `3eca060946` and `14b992c7ca` -> `160e08aa9b`; its
  message gains a paragraph on the restart after a spell and log114's
  Replay result.
- `59cdee1b11` with `d5844036c5` -> `86f27a51d4`.
- `9cfffc26c6` with `a35f55a78e` -> `907ed2ce94`, left where the legs
  were. They are written after the other-axis gate's leg, so moved down
  into `86f27a51d4` they conflict with every test commit in between.

The other-axis gate, the restart confirmation and its copy rule stay
commits of their own. The new head's tree is identical to the old head's.
Copter SITL builds at each of the seven commits whose code changed with
the restart now under them (`160e08aa9b` to `a4aec8ab84`), and
check_branch_conventions passes. `0be392bd9e`, which #35307's description
cites, is now `747f6c8e9c`. #34630, #35147, #35307 and #35312 restacked
on it, each tree unchanged. Backup `pre-squash/33484-1205`. Pushed
`e38e350409` -> `13c9f2a221` (force).

## 2026-12-08: rebased onto master after #35524 merged

rmackay9's #35524 (merged 2026-12-08) puts a `// log XKn:` comment above
every EKF3 log function (`f727d34a16`), where #33484 adds `Log_Write_XKF7`,
and appends two tests where the flow stack registers its own. Conflicts in
AP_NavEKF3_Logging.cpp, AP_NavEKF3_core.h and arducopter.py; the C++ by
hand: XKF7's function and declaration come before master's XKQ and XKFS
comments, with a `// log XKF7:` comment of their own, and `Log_Write_XKF7`
is called beside `Log_Write_XKF5`, outside #35524's gate, so it is still
written for every core. Onto master `9eebb3a8b2`, 19 commits; range-diff
shows only context and the XKF7 comments. SITL (tier 2): Copter and Replay
build, single-precision Replay and AP_DAL_Standalone at the stack top; at
#35312's head EK3_FlowAxisLockoutRecovery, EK3_FlowVelocityAtAidingStart,
OSDEKFLanes, EK3_PerCoreLogging, EK3_PerCoreLoggingGated and Rover's
OSDEKFLanesDCMFallback pass. Pushed `13c9f2a221` -> `6c5552db49` (force).
Record of the sweep: `Tools/SFD/PR_STATUS.md` in the SFD beta, "2026-12-08
(evening)".

## 2026-12-10: #35599 merged; its two SIM_FLOW_QUAL commits drop out

rmackay9's #35599 (merged 2026-12-09) took #33484's two SIM_FLOW_QUAL
commits (SITL and AP_OpticalFlow), patch-identical, with his
OpticalFlowQuality test. Restacked onto master `e14e58d0f3` with no
conflict; the two commits drop by patch-id, 19 -> 17 commits, and the tree
equals master merged with the old head. SITL (tier 2): OpticalFlowQuality
and EK3_FlowAxisLockoutRecovery pass. Pushed `6c5552db49` -> `a0078290ef`
(force). Record of the pass: `Tools/SFD/PR_STATUS.md` in the SFD beta,
"2026-12-10". The description's SIM_FLOW_QUAL line now cites #35599.
