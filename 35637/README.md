# PR 35637: AP_NavEKF3: optionally widen the GPS velocity check at high g

*2026-12-20*: head `3df4f0cd91`, three commits on master `5e0714da7e`,
under the title above; AP-Review ACCEPT there (round 7, below). It opened
as "optionally deweight GPS velocity at high g"; the paragraphs that
follow record the heads it went through.
*2026-12-23*: the PR is still at that head. A further commit, `ffb757c03b`,
is local and held for a decision ("The 2 sigma step on the branch, and
SITL", below).

**It does not deweight.** That went on 2026-12-18. The IMU's velocity
change, decaying over 1.2 s, decides only whether the vehicle counts as
manoeuvring; while it does, over 1 m/s, the velocity check allows for the
receiver's speed accuracy, no more than that change. A sample let in is
fused at its normal weight. Despite the name it is no high-g test: a steady
0.09 g opens it (derived), and it was open in 18-63% of armed GPS steps by
airframe ("The two constants", below).

https://github.com/ArduPilot/ardupilot/pull/35637, opened 2026-12-11 from
andyp1per `ekf3-gps-manoeuvre-deweight` at `f95e0e7e35` on master
`5e0714da7e`, ready for review, titled "... in manoeuvres" until the
rename. Head `d768eba227` since 2026-12-12 (renamed, below), after
`30dad5fa97` answered AP-Review's first round. Four commits: `AP_DAL: tell
the EKF when an accelerometer clipped` (RISI bit 5), `AP_NavEKF3:
optionally deweight GPS velocity at high g` (`EK3_OPTIONS` bit 4,
`GpsHighGDeweight`, behind `EK3_FEATURE_GPS_HIGH_G_DEWEIGHT`), `Tools: add
the EKF3 GPS high-g deweighting build option` and `autotest: replay GPS
high-g deweighting through an accel clip`. Not flown with the option on;
flown with it on 2026-12-18 (logs 34 and 35, below).
Reworked 2026-12-18 on top of that head, not pushed: the option now widens
the GPS velocity check by the receiver's speed accuracy while the IMU shows
a manoeuvre, and the clip stand-down and the AP_DAL commit go ("Widening the
check by the receiver's speed accuracy instead", below). On 2026-12-19 the
option was renamed `GpsHighGVelCheck` and its lag set to 1.2 s, and SITL's
speed accuracy fixed on its own branch ("1.2 s, the rename and SITL's speed
accuracy", below).
Names before the rename, as the sections below use them:
`GpsManoeuvreDeweight`, `EK3_FEATURE_GPS_MANOEUVRE_DEWEIGHT`, members
`gpsManoeuvre*`, `gpsVelObs*` and `lastAccelClip_ms`.

Flash on MatekH743: 724 bytes at `f95e0e7e35`, 820 at `30dad5fa97`, 796
at `d768eba227`.
MatekF405 at `30dad5fa97`: 32 bytes, the RISI flag, as the feature is
compiled out on 1 MB boards (CI's size table at `f95e0e7e35` had +776 there).
Local backups: `pre-squash/ekf3-gps-manoeuvre-deweight-20261211` (before the
first fold), `pre-review2/ekf3-gps-manoeuvre-deweight-20261212` (the
round-one fixes before they were folded) and
`pre-highg/ekf3-gps-manoeuvre-deweight-20261212` (the rename before it was
folded).

## Radius 0: deweighting a failed sample (2026-12-23)

At `EK3_GLITCH_RAD` 0 a GPS sample that fails its check is fused at full
weight, so this option changes the ratios there and no state. Two ways to
make it matter were prototyped with it and replayed over the corpus:
peterbarker's #35463 (`6fa0058e1c`), which deweights a failed sample by the
root of its test ratio, and a narrower one that deweights only the samples
this option's widening is open for. **Neither is worth having: full weight,
as the code does today, did best** (`tools/glitch0_20261223/`).

1,080 distinct logs, 36 of them from RP2350 boards and two the throw quad's
logs 33 and 34, on SFD topup20 and alpha3's EKF with the head's code. With
its bits off the prototype replays log 34 exactly as stock does. A sample
fails at radius 0 on 176 logs (17 RP2350); the rest cannot differ. 131 had
enough moving flight to score in the 10 s after a failure: 209 cores, 7 of
them diverged at full weight and left out of the first column.

| At radius 0, against full weight | Velocity error against the IMU, mean change (95%) | Logs over 5 m worse, better on peak position |
|---|---|---|
| #35463 | +0.13 m/s (0.04 to 0.31) | 20, 0 |
| #35463 and this option | +0.12 m/s (0.04 to 0.26) | 18, 0 |
| The same, full weight while `badIMUdata` | +0.05 m/s (-0.01 to 0.13) | 14, 0 |
| By the ratio, not its root, and this option | +0.46 m/s | 21, 0 |
| Only the samples this option widens for | 0.00 m/s (-0.01 to 0.02) | 0, 0 |

- The IMU's velocity is drift-corrected to the GPS over 4 s either side.
  Position is against the GPS, which favours full weight; the velocity
  column does not, and agrees. The intervals resample airframe groups (23).
- With the IMU not suspect (no clip, no bad IMU flag, a second IMU agreeing)
  #35463 with this option was better on 7 cores and worse on 8, so there is
  no group of logs it clearly helps.
- This agrees with peterbarker's finding on #35463 from six other logs
  (2026-12-09), that full weight beats both scalings.
- What this option gives at radius 0 is the ratios. Logs where a model of
  Copter's EKF check (threshold 1.0, not each log's own) reaches its count
  of 10: 31 without it, 25 with it. On the RP2350 logs, rows failing the
  velocity check fall from 815 to 220.
- Radius 25 was far worse than 0 on these logs: over 5 m worse on peak
  position on 33 logs and better on 1 with the option off, 26 and 0 with it
  on.

Limits: Replay re-runs the estimator, not the vehicle; many of the logs were
sent in for a fault, so failures are commoner than in normal flying.

### At radius 25 the option can also do harm

Against radius 25 with the option off, peak position error is over 5 m
better on 21 logs and worse on 8. The worst is an RP2350 quad's log 3
(`INS_GYR_ID` 4456706, `STAT_BOOTCNT` 25, flown at radius 0): 266 m with it,
37 m without, 28 m at radius 0. The widened check took some 2 s of samples
the plain one refuses (12, from 268.5 s); the bad IMU detection, which
starts fusing every sample at 271.3 s without the option, did not trigger
with it, and the estimate ran off until a reset at 278.5 s. Why it did not
trigger is not known.

### Superseded 2026-12-23: the widening hides the evidence

The cause above is now known (`tools/radius25_20261223/`, Replay). In the
manoeuvre the EKF's velocity ran some 30 m/s from the GPS on every arm. The
bad IMU test wants the height and vertical velocity errors both over 3 sigma
with the same sign. The samples the widening lets in shrink both: at 271.1 s
the height error reached 5.9 m of the 6.0 needed with the option on and
8.9 m with it off. With no detection the GPS was refused for 7 s, to the
position timeout's reset. The finding above stands for what the option does.

- Scaling the test's threshold moves the outcome: at 0.97 the option on
  recovers, at 1.6 the option off runs off too.
- Not chance alone: on the 176 affected logs at radius 25 the option loses
  30 detections on 16 logs and adds 10 on 5; 6 of those lost end in a GPS
  lockout. Lockouts of 3 s or more still fall, 586 to 370.
- It does not explain all 8 worse logs: three have no detection on either
  arm. Those were not traced.

| Radius 25 | Off | On | On, 2 sigma while the widening is open |
|---|---|---|---|
| Bad IMU detections | 159 | 139 | 231 |
| GPS lockouts of 3 s or more | 586 | 370 | 357 |
| Logs over 5 m better, worse than off (of 131) | - | 21, 8 | 27, 4 |
| Logs at the modelled EKF check's count | 40 | 31 | 26 |
| Log 3's peak position error | 37 m | 266 m | 17 m |

The last column is a prototype, using the step the test already has for the
time after a detection. Against the option as it is: IMU velocity error
-0.07 m/s (95% -0.16 to -0.01), 6 logs over 5 m better and 1 worse (10 m).
Its cost is more detections, each of which fuses every GPS sample for 10 s,
a real glitch's included, and can start Copter's vibration compensation.
The corpus that suggested it is the one it was scored on.

Measured and rejected: not correcting the vertical velocity from a sample
only the widening lets in, so as to keep the evidence. Log 3's errors then
reach 0.93 of the threshold against 0.98, so it still runs off.

### The 2 sigma step on the branch, and SITL (2026-12-23)

Local commit `ffb757c03b` on `3df4f0cd91`, its own commit as it has not
flown, not pushed. On the 36 RP2350 logs at radius 25 it replays as the head with the
option off, and on 28 with it on; log 3 parts from the option-off estimate
by 22 m, the head by 264 m. `test.Copter.Replay` passes and SITL builds
without the feature.

SITL (`tools/radius25_20261223/sitl_faults.py`): rolls of 50 degrees either
way in AltHold, one IMU, the GPS 0.3 s late and reporting 1.5 m/s, radius
25, the fault on for 10 s, three runs each (two in one case). SITL sends no
usable accuracy itself, so the scratch build does.

| Fault | Detected after: off / head / 2 sigma | Peak height error, m | Peak position error, m |
|---|---|---|---|
| IMU Z +3 m/s/s | 3.7 / 3.7 / 2.9 s | 8.3 / 8.1 / 5.7 | 4.4 / 4.4 / 4.2 |
| IMU Z -6 m/s/s | 2.5 / 2.5 / 2.1 s | 9.1 / 8.8 / 6.5 | 6.8 / 5.5 / 5.0 |
| IMU Z +1.5 m/s/s | 6.3 / 7.1 / 4.3 s | 8.6 / 9.4 / 5.1 | 3.6 / 3.2 / 2.8 |
| IMU Z +1 m/s/s | never / never / 6.3 s | 8.3 / 8.1 / 5.6 | 2.0 / 2.0 / 3.3 |
| The same, a 55 m GPS jump at 5 s | never / never / 6.3 s | 8.2 / 8.1 / 5.6 | 2.0 / 2.0 / **107** |
| GPS velocity +5 N, +3 down, m/s | never | 1.1 / 1.0 / 1.0 | 41 / 75 / 75 |
| IMU X +6 m/s/s | never | 0.5 / 0.4 / 0.4 | 194 / 248 / 248 |

- The cost: at 1 m/s/s only the 2 sigma step detects, and a GPS jump the
  other two refuse is then fused. From 1.5 m/s/s up all three do that.
- No false detection in eleven scenarios without an IMU fault (steady and
  climbing rolls, GPS noise, a 55 m jump, GPS velocity errors); the nearest
  came to 0.53 sigma. SITL's IMU is near perfect, so this says little about
  a real one: the corpus has 110 detections only the step makes.
- The last two rows are the option's, not the step's: it takes in more of a
  GPS velocity error of a size the receiver half admits, and hides more of a
  horizontal IMU error. Neither is seen by the vertical test.
- Not flown. No autotest covers the step: SITL reports no usable speed
  accuracy until its own fix lands.

## Flown at `3df4f0cd91` on the RP2350 quad (2026-12-22, log 59)

`alpha3-auto-acro` `8ffdd328b5` carries the head's three commits
patch-identical, and log 59 (`INS_ACC_ID` 4456706, `STAT_BOOTCNT` 66,
Raspberry Pi's R4 board) is the head's first flight on this quad.
`EK3_OPTIONS` 16, `EK3_GLITCH_RAD` 0, `EK3_VEL_I_GATE` 500, `LOG_REPLAY` 1,
and `FS_EKF_THRESH` still 1.1. 107 s from takeoff to disarm: Loiter,
AutoAcro's display from 40.4 m to the end of move 13, Loiter. EKF against
GPS -0.06 m/s mean, no clips, no "GPS Glitch", no height step over 0.7 m.

Replay at `8ffdd328b5` reproduces the flight to 0.0002 m/s and 0.0003 m.
Peak `XKF4.SV`, logged at 10 Hz (`replay_moves.py`):

| Move | On, as flown | Off, Replay with `EK3_OPTIONS` 0 |
|---|---|---|
| 2 FloatLoop | 0.42 | 0.60 |
| 4 Immelmann | 0.40 | 0.52 |
| 6 JuicyFlick | 0.44 | 0.76 |
| 8 PivotLoop | 0.32 | 0.44 |
| 10 FloatImmel | 0.27 | 0.38 |
| 12 Split-S | 0.40 | 0.50 |
| Whole log | 0.50 | 0.76 |

- No row reaches 0.8 with the option on or off, so the flight shows the
  check lowering the ratio in every figure and doing no harm, not saving a
  sample that would have failed. Log 33 on the throw quad (below) and the
  replay of log 35's Split-S are the hard cases.
- Velocity and position are identical on and off, at `EK3_GLITCH_RAD` 0
  and, as no sample fails, at 25 too (`state_diff.py`).
- The missing glitch is not the option's doing. The receiver's reported
  speed accuracy peaked at 1.76 m/s, against 3.05 in log 35 and 2.58 in
  log 52, which both glitched.
- In the float loop the GPS lagged the EKF by 0.2 s at best fit
  (`figure_ekf_gps.py`).
- Every figure would have stayed inside `FS_EKF_THRESH` 0.8, but the float
  loop on its own at 0.8 is still owed.
- Posted on the PR the same day (issuecomment-7964285267). Log 33, the throw
  quad's, has not been.

## Flown again at `3df4f0cd91` on the throw quad, the GPS poor (2026-12-22, log 34)

The same quad, build and settings as log 33 below, bit 8 on and
`EK3_GLITCH_RAD` 0, but for the height settings (`EK3_HGT_I_GATE` 500,
`EK3_RNG_USE_HGT` 15, `RNGFND1_MAX` 25). Log 34 (`INS_GYR_ID` 3408138,
`STAT_BOOTCNT` 155) is 113 s of ACRO at up to 36.9 m/s and 5.3 g, then 22 s
of Loiter, the GPS lane primary. Replay at `21238bbc` reproduces both cores
exactly.

The GPS was poor: satellites fell from 16 to 9, `GPA.SAcc` reached 5.8 m/s
and was over 1.5 m/s in 28% of samples, its height read some 40 m under the
baro's at worst, and "GPS Glitch or Compass error" showed for 74 s. Lost
satellites in steep banks and inverted flight would fit; the cause is not
established.

| GPS lane, takeoff to landing | SV rows >= 1, peak | SP rows >= 1, peak | EKF check's count |
|---|---|---|---|
| Radius 0, on, as flown | 110, 3.08 | 45, 1.44 | 9 (10 at one phase of five) |
| Radius 0, off, Replay with 222 | 240, 3.19 | 45, 1.44 | 10 (11 at one phase) |
| Radius 25, on, Replay | 110, 3.08 | 50, 1.62 | 10 |
| Radius 25, off, Replay | 278, 3.21 | 0, 0.75 | 0 |

The count is a model of Copter's EKF check on the logged ratios
(`tools/replay_20261222/ekf_check_count.py`), which trips at 10. The flight
did not trip.

- At radius 0 the option moved no state, as in log 33: velocity, position
  and height replay identical on and off. It more than halved the rows
  failing the velocity check. The model puts the flight one count short of
  the failsafe with it and at the failsafe without it, a margin too thin
  to call a save.
- At radius 25 it does move the estimate. On and off part from 166.6 s, by
  up to 10.1 m/s at 173.1 s and 23.5 m at 173.9 s, over 1 m/s for 35 s in
  all. On stays within 1.0 m/s and 3.9 m of the flown estimate; off is up
  to 9.3 m/s from it.
- Which was nearer the truth is not known. The GPS is the thing in doubt,
  and the flow lane was itself unreliable in this ACRO.
- At radius 25 the modelled count is higher with the option on, 10 against
  0: velocity and position fail together at 172-173 s with it, and no
  position row fails without it. Why the position check passes with it off
  was not looked into. One event, so not a trend.

## Flown at `3df4f0cd91` on the throw quad (2026-12-22, log 33)

The SFD beta's 4.7.4 refresh1 topup20 (`21238bbc`) carries this PR at its
head `3df4f0cd91` (since topup16) as `EK3_OPTIONS` bit 8, and log 33 is
that head's first flight with the option on. The throw quad as on
2026-12-18: `EK3_OPTIONS` 478, `EK3_SRC_OPTIONS` 8, `EK3_GLITCH_RAD` 0,
`EK3_VEL_I_GATE` 500, the GPS at 5 Hz (`GPS1_RATE_MS` 200). 163 s of ACRO
at up to 26.3 m/s and 30.6 m, then Loiter to a landing, the GPS lane
primary. Replay at `21238bbc` reproduces both cores exactly.

| Phase | `XKF4.SV` rows >= 1, peak: on, as flown | off, Replay with 222 |
|---|---|---|
| Loiter, the flight before | 0, 0.29 | 0, 0.32 |
| ACRO | 0, 0.66 | 36, 1.11 |
| Loiter after the ACRO | 0, 0.53 | 0, 0.53 |

- The 36 rows are one event, 525.5-526.9 s. Neither run would trip
  Copter's EKF failsafe: position and compass stayed under 0.27 and 0.64.
  No "GPS Glitch or Compass error" in the flight (`GPA.SAcc` p95 1.32
  m/s).
- The option moved no state. Core 0's velocity and position replay
  identical on and off, no difference of 1e-4 in any row, through the
  1.4 s where it changed the ratio. This is the zero-radius path recorded
  under "Widening the check..." and "Other checks": a sample that fails
  the check is fused anyway, and the scaling that path applies is
  recomputed away before the gain (`AP_NavEKF3_PosVelFusion.cpp` 1318
  against 1517 at `21238bbc`). So on a vehicle with `EK3_GLITCH_RAD` <= 0
  the option changes only what reads the ratio: the EKF failsafe and,
  without `EK3_OPTIONS` bit 1, lane health. Lane health was off here.
- Upstream already has that fix open: peterbarker's #35463, opened
  2026-11-30, applies the scaling at the gain by the square root of the
  test ratio. tridge requested changes on 2026-12-08: the zero radius is
  for vibration at high g with the GPS fine, not for GPS glitches, and he
  asked for andyp1per's and MichelleRos's old Replay logs to test against.
  On 2026-12-09 peterbarker found full weight did better than the ratio or
  its square root on six BraveHeart logs, and put the choice to an EKF
  maintainer.

## Flown again at `d768eba227` (2026-12-22, log 52)

The RP2350 quad, now on Raspberry Pi's R4 board, flew `alpha3-auto-acro`
`a86e4919d7`, which carries the old head `d768eba227` (all four patch-ids
match) and none of `3df4f0cd91`'s three commits: a flight of the
superseded deweighting, not of the PR's code. `EK3_OPTIONS` 16,
`EK3_VEL_I_GATE` 500, `FS_EKF_THRESH` 1.1, `LOG_REPLAY` 1. Log 52
(`STAT_BOOTCNT` 54) is AutoAcro's display to move 7: no velocity test ratio
over 0.46 (the JuicyFlick; 0.38 in the Immelmann) while GPS velocity was
7-9 m/s off the EKF's as the Immelmann rolled upright, the GPS lagging the
pull by 0.2-0.3 s at best fit. "GPS Glitch or Compass error" came at the
Immelmann's end with 2.58 m/s reported speed accuracy, which the
deweighting does not touch, and the height step after it was EKF3's baro
offset filter (the RP2350 repository's `Tools/RP2350/HISTORY.md`,
2026-12-22, afternoon). Not replayed with the option off. The PR's head
goes onto `alpha3-auto-acro` for the next flight.

The head on alpha3's EKF, replayed (2026-12-22): `alpha3-auto-acro-35637v2`
`8ffdd328b5` (alpha3 `5e0083bde2`, the ten AutoAcro commits, this head's
three commits patch-identical, #35649), its Replay built without warnings.
Each log twice, bit 4 on and `EK3_OPTIONS` 0, core 0 at `C` 100
(`tools/replay_20261222/`: `replay_moves.py`, `sv_runs.py`,
`pd_steps.py`):

| Log | Velocity, on against off | Peak SV on / off | Over 0.8, on |
|---|---|---|---|
| log30 (4456706/99), the float loop | identical | 0.77 to the trip, 0.93 after the display ended / 1.62 | 0.6 s, after "display complete" |
| log35 (4456706/114), the display | identical | figures 0.37-0.56, the Split-S's end 0.86 / 3.90 | 0.3 s, the Split-S's end |
| log52 (4456706/54), the display on the R4 | identical | figures 0.24-0.59 / 0.96 | none |

On this quad `EK3_GLITCH_RAD` is 0 and one core runs, so a failed sample
is fused anyway and the check changes the ratios alone, as the 109-log A/B
found at radius 0 (above). Against the flown deweighting the velocity
differs by up to 0.78 m/s (log 35) and 0.53 (log 52), the deweighting's own
effect. log52's height steps replay as flown (-4.46 against -4.49 m, then
+1.24 against +1.12). `test.Copter.Replay`,
`test.Copter.AbsorbFastYawCorrections` and `test.Plane.EK3GPSHighGLaunchYaw`
pass on the branch. The RP2350 flight card is rewritten for this head
(`Tools/RP2350/flight-test/FLIGHT_CARD_alpha3_autoacro.md`).

The same three logs at `EK3_GLITCH_RAD` 25 (`--parm EK3_GLITCH_RAD=25`, bit
4 on and off), where a failed check is not fused, so the option can move
the estimate:

| Log | Velocity, on against off | Rows with SV >= 1, on / off | What radius 25 does |
|---|---|---|---|
| log30 | identical in the loop to the trip; up to 0.53 m/s after it | 0 / 16 | rejects the lagged GPS velocity with the option off |
| log35 | identical to the Split-S; up to 2.7 m/s after it | 0 / 18 | rejects GPS position after the glitch as well |
| log52 | identical | 0 / 0 | nothing: no sample fails even with the option off (0.96) |

log35's difference after the Split-S is mostly not the option's. The GPS
position check failed after the glitch (`SP` 1.07-1.34 for about 4 s with
the option on, 1.13-1.51 for about 6 s off); this PR widens only the
velocity check, and at 25 the position is rejected, so the estimate parts
from the flown one by up to 4.2 m/s and then comes back about 6 m to the
GPS in 0.5 s (`ne_steps.py`: 1-2 m a sample at 181.5-181.9 s with the
option on, 183.5-183.9 s off, from the log's first message as
`log_extract.py` counts). Those runs follow the GPS more closely than
the flown estimate did (`vel_compare.py`), a GPS that was lagging and
reporting 3 m/s of speed accuracy, so which was nearer the truth is not
known; an IMU truth (`tools/sacc_check/score_imu.py`, built for the
corpus layout) has not been run on them. The height steps happen at both
radii (log30: -5.4 m, then -12.1 at 163.7 s with the option on, 8 s
sooner than off, -11.5 at 171.7 s, and as flown, at 172.05). Replay
re-runs the estimator only, so it cannot show how Loiter or AutoAcro would
answer a 6 m pull. A flight of the RP2350 quad at radius 25 was discussed,
not decided.

## Flown with the option on (2026-12-18, logs 34 and 35)

The RP2350 quad flew `alpha3-auto-acro` `8346ad8e55`, which carries this
PR at `d768eba227` (all four patch-ids match), with `EK3_OPTIONS` 16,
`EK3_VEL_I_GATE` 500, `FS_EKF_THRESH` 1.1 and `LOG_REPLAY` 1. Log 34
(`STAT_BOOTCNT` 113) is three Loiter flights, the first to 14 m/s at up to
61 deg of pitch; log 35 (114) is AutoAcro's display, 13 of its 20 moves.
Not the like-for-like with log 30: no float loop on its own, and the
threshold was still 1.1.

Replay at `8346ad8e55` (`tools/ab_replay.py`, `tools/att_diff_q.py`):
log 35's run with the option as flown reproduces the flight's core 0 to
1.8e-4 m/s and its XKF4 exactly. Log 34's does not (0.5 m/s, 5 m):
`LOG_DISARMED` 2 stopped its log for 12 minutes on the ground, so Replay's
filter diverges after the gaps, and its numbers are indicative.

| Window | `XKF4.SV` peak, option off | on, as flown |
|---|---|---|
| Log 35, line 1 | 0.58 | 0.17 |
| Log 35, float loop (8 m, 13.5 m/s) | 0.39 | 0.11 |
| Log 35, Immelmann | 0.55 | 0.40 |
| Log 35, juicy flick | 0.46 | 0.45 |
| Log 35, pivot loop | 0.73 | 0.24 |
| Log 35, float Immelmann | 0.76 | 0.49 |
| Log 35, Split-S | 3.90 | 0.54 |
| Log 35, 15 s after the abort | 2.67 | 1.17 |
| Log 34, fast Loiter flight | 0.61 | 0.36 |

- Without the option the Split-S would have tripped the applet's EKF/GPS
  watch at either threshold; with it the display flew on to its next
  gate. The watch did not trip in the flight.
- What the option moved: velocity 0.09 m/s median and 0.78 at most while
  moving (log 35), 0.12 and 0.50 in log 34's Loiter, as log 29's replay
  predicted (0.12, 0.57); attitude 1.3 deg at most in log 35 and 2.7 in
  log 34, from the quaternions (log 35's Euler read 10.5 deg, folded);
  height 0.47 m at most.
- EKF against GPS (`ekf_gps_check.py`): -0.10 m/s mean in log 35, -0.06
  in log 34, no IMU clips at up to 6.5 g.
- The Split-S's "GPS Glitch" (reported speed accuracy 3.05 m/s) and both
  height steps followed as the replays of logs 29-32 predicted: -3.5 m at
  the fall back to the baro, which LoopSpin's gate then read, and +8.5 m
  at "Glitch cleared" 9 s later. Replayed off and on, the glitch comes at
  the same instant and the steps nearly match (-3.9 and -3.8 m, +8.7 and
  +8.5 m; `tools/hsteps.py`), so the option does not cause or cure them.
- Posted on the PR the same day (issuecomment-7843212870), with "Tested on
  hardware" ticked and the description's "Not yet flown with the option
  on" replaced by the display's result.
- The card's prediction for the display, 0.12-0.30 at gate 500 from logs
  31-32 replayed, was low for the Immelmann, juicy flick, float Immelmann
  and Split-S (0.40-0.54); all stayed under 0.8.

## Flown on the throw quad (2026-12-18, logs 22 and 25)

The SFD beta's 4.7.4 refresh1 topup7 (`3e6a4e1e`) carries this PR at
`d768eba227` as `EK3_OPTIONS` bit 8, as bits 4-7 are taken there, with
4.7's external-nav variable name; `git range-diff` shows nothing else.
The throw quad (TBS_LUCID_H7, a u-blox M10 at 5 Hz, `GPS_NAVFILTER` 8)
flew `EK3_OPTIONS` 478 from boot, its GPS lane and a flow lane on
separate cores (`EK3_SRC_OPTIONS` 8), with `EK3_GLITCH_RAD` 0,
`EK3_VEL_I_GATE` 500 and `LOG_REPLAY` 1. The GPS lane was primary
whenever the numbers below are taken.

- Log 22 (3408138/124): 171 s of Loiter at a median 4.3 m/s and up to
  12.6 m/s, 2.07 g at most. It replays exactly at topup7. Replay without
  the option (222) moves only the GPS lane, by up to 0.42 m/s, 0.46 m and
  1.4 deg, the largest at 1.3-1.8 g. Against GPS taken 0.15 s late the
  GPS lane reads 0.338 m/s median and 0.924 p95 with the option, 0.321 and
  0.909 without; `XKF4.SV` p99 0.17 against 0.21, max 0.46 against 0.47.
  In Loiter it costs 0.01-0.02 m/s of agreement with GPS.
- Log 25 (3408138/128): 131.6 s of ACRO at up to 30.2 m/s and 800 deg/s,
  then Loiter and an RTL that `WP_SPD` 40 and `WP_ACC` 60 took to 31 m/s
  within a second. In the flight `XKF4.SV` passed 1 once (1.07) and `SP`
  stayed at or under 0.66. Its four "GPS Glitch or Compass error"
  messages, each cleared, came from the receiver's speed accuracy, not the
  innovation tests: `GPA.SAcc` rose to 2.0-2.9 m/s in the hard pulls,
  against EKF3's in-flight limit of 1.5 m/s on its filtered value. The
  option does not act on that check. Log 35's Split-S glitch above (3.05
  m/s) is the same mechanism. The accelerometers clipped (20 and 23) in
  the second the ACRO began, not in the glitch windows.
- Log 25 does not replay. Both cores part from the flight at arming
  (320.36 s), where the flight's `XKFS.MAG_FUSION` is 3, the yaw anchored
  on the ground under `EK3_MAG_CAL` 7, and Replay's is 2. Only Replay then
  reports "ground mag anomaly, yaw re-aligned", and its GPS lane ends up
  to 5.7 m/s from the flight's. There are no log drops, and log 22 on the
  same airframe and settings replays exactly; the cause is open. Replays
  with 478 and 222 differ only on the GPS lane (`SV` p99 0.72 with the
  option, 1.04 without; max 1.33 and 1.36), but neither is the flight, so
  these are indicative only.

- Log 26 (3408138/131): log 25's flight again with the GPS at 10 Hz
  (`GPS1_RATE_MS` 100), 170 s of ACRO at up to 28.3 m/s and 5.45 g. It
  replays to float rounding, so it gives the comparison log 25 cannot.
  Replay without the option: the GPS lane's `XKF4.SV` p99 0.97 and max
  1.19, against 0.86 and 1.14 as flown; the glitch flag up 12.7 % of the
  flight either way, as it comes from `GPA.SAcc`. At 10 Hz SAcc was over
  1.5 m/s for 2.7 % of the ACRO's samples against log 25's 5.3 % at 5 Hz,
  but the GPS still lagged the EKF by 0.20 s against 0.22. The EKF's bad
  IMU data test held the GPS lane's vertical velocity on GPS for spells
  of 10-15 s in the ACRO with the option and without it, so not the
  option's (`XKF3.IVD` reads exactly 0 while it does).

## Forensic review of the 2026-12-18 flights (instrumented Replay)

What bit 8 (bit 4 upstream) did step by step, from a Replay that prints
each GPS velocity test: the variance it added, the test ratio, the
innovations, and a shadow lag estimate that runs with the option off too,
so an option-off run shows what it would have done (`tools/forensic/`).
Each log was replayed as flown and with the bit flipped. The throw quad's
logs 22, 26 and 27 and the RP2350 quad's log 35 replay exactly; log 34
matches until its logging gaps (444 s); a 6-inch quad's logs 23-25 (bit
off, Alt Hold with the throttle pumped) start at arming, so their replays
are their own EKF, not the flight, and are indicative. The yardstick for
accuracy is the GPS velocity shifted back by its best-fit lag behind the
EKF; it is GPS itself, so it favours an EKF that follows GPS, and a small
loss of agreement is expected even where bit 8 is right.

| Log | Peak | Steps it acted | Extra sd p50 / p95 | Rejected (ratio >= 1), off -> on | Worst ratio, off -> on | Velocity vs lagged GPS rms, off -> on |
|---|---|---|---|---|---|---|
| RP2350 quad, 35 (AutoAcro) | 6.5 g | 34% | 1.5 / 5.0 m/s | 13 -> 4 | 15.2 -> 1.37 | 2.149 -> 2.150 m/s (260 ms) |
| Throw quad, 26 (ACRO) | 6.9 g | 59% | 3.3 / 5.0 | 16 -> 6 | 1.43 -> 1.31 | 1.74 -> 1.85 (180 ms) |
| Throw quad, 22 (Loiter) | 2.1 g | 64% | 1.7 / 4.0 | 0 -> 0 | 0.22 -> 0.22 | 0.427 -> 0.438 (140 ms) |
| Throw quad, 27 (Alt Hold hover) | 4.6 g | 0.3% | - | 0 -> 0 | 0.04 -> 0.04 | 0.097 -> 0.097 |
| 6-inch quad, 23-25 (replay's EKF) | 2.2-3.7 g | 0.5-4.6% | up to 1.0 | 0 -> 0 | 0.10 at most | unchanged |

- On the receiver it was written for it does its job: the Split-S that
  would have rejected GPS velocity at a ratio of 15 stays at 1.37, and
  rejections fall from 13 to 4, with velocity accuracy against the lagged
  GPS unchanged.
- On the throw quad's receiver it acts far more than its error warrants.
  Its lag estimate, in the steps over 1 m/s, came to 3 times the GPS's
  actual disagreement in the ACRO (fit 0.31) and 12 times in the Loiter
  (0.08); on the RP2350 quad 0.59. A first-order lag of 0.6 s, fitted to
  the RP2350 quad's receiver, overstates a receiver lagging 0.14-0.18 s
  by about that much: it deweighted GPS on 64% of the steps of a gentle
  Loiter, where the GPS was within 0.22 m/s (p50) of the EKF.
- In log 26's ACRO it kept 10 of 16 rejected steps in, but the velocity
  agreed worse with the lagged GPS (rms 1.74 to 1.85, p95 3.41 to 3.75);
  the vertical axis agreed better (1.21 to 1.14). Moved by up to 3.2 m/s.
- It stood down on 378 of the 1,489 steps of log 26 where it would have
  acted: 347 on the EKF's bad IMU data test, 25 in a clip hold, 6 on the
  vertical axis rule. The bad IMU data spells are the hardest flying.
- The receiver's reported speed accuracy predicts the disagreement about
  as well as the lag estimate (correlation 0.33 against 0.38 on log 26,
  0.52 against 0.51 on log 35), but where the disagreement exceeded 2
  m/s it read a median 0.86-0.94 m/s against the estimate's 2.06-4.77.
  EKF3 already uses it as the GPS velocity noise in fusion; the
  innovation check uses a fixed noise plus `accNavMag`. The receiver
  under-reports and the lag estimate over-reports on these receivers.
- No EKF message, lane switch or glitch flag changed in any log; the
  glitch flag (12.3% of log 26) is the receiver's speed accuracy.

So the option is worth having where the receiver lags by about its time
constant, and costs a little accuracy where it lags less. A lag the EKF
measures, rather than a constant fitted to one receiver, would answer
both; not tried.

### Superseded 2026-12-20: log 22's lag is 0.01 s, not 0.14

The yardstick in the table above is wrong at low speed. `a35637.py`
rebuilds the GPS velocity from `GPS.Spd` and `GPS.GCrs`, and below 8 m/s
the u-blox smooths its course: on log 22 the course is 6.5-9 deg (median)
from the velocity vector's between 2 and 6 m/s, up to 33 deg at p95, and
equal to it above 8 m/s. The EKF is given the vector (`RGPJ.VX`, `VY`).

log 22's GPS lane, Replay at `c9fabd2380`, best lag behind the EKF:

| GPS velocity taken from | Lag | rms | Median | p95 |
|---|---|---|---|---|
| `Spd` and `GCrs`, as above | 0.14 s | 0.470 m/s | 0.326 | 0.916 |
| the velocity vector | 0.01 | 0.245 | 0.176 | 0.456 |

- The IMU alone gives 0.01 s as well (95 % 0.01-0.02), with either core's
  attitude, and so does the flow lane's velocity, which uses no GPS.
- The throw quad's lag differs by boot: 0.01 s on log 22, 0.04 on 27,
  0.12-0.14 on 25 and 0.14-0.21 on 26. So "a receiver lagging 0.14-0.18 s"
  holds for logs 25 and 26 only. The rows for slow flight (22, 27 and the
  6-inch quad's hovers) want the vector before their rms is used; log 26's
  ACRO is nearly all above 8 m/s and stands.
- The conclusion does not change: a fixed 0.6 s overstates this receiver,
  more so on log 22.
- The fits in the next section use the vector, but their delays start at
  the driver's 0.12 s, so a boot that lags less reads there as no extra
  lag. The throw quad's gentle samples include logs 22 and 27 and its hard
  ones 25 and 26, so part of its lag's growth with the dynamics may be the
  difference between boots. Not refitted.

Why log 25 does not replay, left open above, is known too: nothing was
logged from 52.75 s to its arming at 323.31 s (`TimeUS`), and the quad was
turned about 150 deg meanwhile. Replay matches the flight up to the hole
and starts the flight with the old heading.

## The M10's lag against the dynamics (2026-12-18)

The RP2350 quad, the throw quad and a third quad fly the same receiver:
a u-blox M10 (ROM SPG 5.10) at 5 Hz (one log at 10 Hz), `GPS_NAVFILTER`
8, `GPS1_DELAY_MS` 0, so the driver's 0.12 s on 4.7 and master alike. The
reference is the IMU's own velocity: the EKF's delta velocities
integrated, printed by an instrumented Replay (`tools/forensic/`,
`apply_patch.py`), against each GPS sample at its delay-compensated time.
A running median over +-4 s takes out the IMU's drift, and a constant
heading correction is fitted per log (-6 to +15 deg). Logs: the RP2350
quad's 29-32, 34 and 35 (7,529 samples), the throw quad's 13-16, 22 and
25-27 (13,574), the third quad's 113-115 (4,399); `lagfit.py`,
`lagmodel.py`.

Extra lag beyond the 0.12 s, as a first-order time constant, by the
largest acceleration in the second before the sample:

| Peak | RP2350 quad | Throw quad | Third quad |
|---|---|---|---|
| under 0.5 g | 0.02 s | 0.02 s | 0.02 s |
| 0.5-1 g | 0.02 | 0.04 | 0.02 |
| 1-2 g | 0.02 | 0.10 | 0.02 |
| 2-3 g | 0.04 | 0.14 | 0.02 |
| 3-4 g | 0.16 | 0.16 | 0.02 (61 samples) |
| 4-6 g | 0.26 | 0.22 | - |

- The RP2350 and throw quads agree from 3 g. Their whole-log lags
  differed (0.26 s and 0.14-0.18 s) because log 35 is nearly all figures
  and log 22 a gentle Loiter.
- A lag that follows the dynamics, 0.06 s per g of that peak, capped at
  0.4 s and fitted on the throw quad, takes the RP2350 quad's error at a
  peak of 2 g or more from 4.16 to 2.60 m/s rms (its best constant lag
  3.54, its own fit of the same form 2.52) and overall from 0.78 to 0.61.
  Fitted on the RP2350 quad it transfers less well, as its logs have few
  samples between 1 and 3 g.
- It makes the third quad worse (0.48 to 0.75 m/s): that receiver showed
  no extra lag even through 10-15 m/s of horizontal velocity change in
  0.5 s, where the throw quad's lagged 0.14 s with 3.5 m/s of error.
  Signal does not explain it (the throw quad had the most satellites, 26
  median, HDOP 0.53, against 17 and 0.83). The cause is open.
- Even the best model leaves 1.7-2.6 m/s rms at the high peaks, so the
  error is not all lag.
- Against these, bit 8's fixed 0.6 s is 2-4 times the lag at 4-6 g, over
  ten times it below 2 g, and wrong for a receiver that does not lag. A lag
  the EKF learns from its own GPS innovations against the IMU's velocity
  change would cover all three; not tried.

### Superseded 2026-12-18 by the AutoAcro logs

Two more quads fly the same M10 at the same settings: the AutoAcro quad
(85 replayable logs, boots 95-502, July to October, SFD 4.7.0 betas and
4.6.3) and an earlier AutoAcro quad (7 logs, boots 810-852). Their
85,000 GPS samples, through the same instrumented Replay and fit, include
5,000 at a peak of 3 g or more and 1,860 at 6-8 g. Neither shows extra lag
at any level, and nor does the third quad above; median horizontal error,
the score here so that one log with a broken reference (a 320 m/s
residual) cannot decide a bin:

| Peak | AutoAcro quad | Earlier AutoAcro quad | Third quad | RP2350 quad | Throw quad |
|---|---|---|---|---|---|
| 2-3 g | 0.02 s (0.5 m/s) | 0.02 (0.3) | 0.02 (0.2) | 0.02 (0.6) | 0.12 (1.9 -> 1.2) |
| 3-4 g | 0.02 (0.7) | 0.02 (0.6) | 0.02 (0.5) | 0.12 (1.0 -> 0.8) | 0.22 (1.9 -> 0.9) |
| 4-5 g | 0.02 (0.8) | 0.02 (0.6) | - | 0.24 (2.8 -> 1.8) | 0.26 (2.2 -> 1.2) |
| 6-8 g | 0.02 (1.6) | 0.02 (0.9) | - | - | 0.06 (1.2 -> 1.1) |

- Every series logged the driver's 0.12 s as the GPS delay (`RGPI.Lg`), so
  the compensation is the same everywhere. Below 1 g no series lags, so
  this is not transport delay: two installations' receivers fall behind in
  hard pulls and three do not, on the same chip, ROM, rate and dynamic
  model setting. The RP2350 quad flies the same AutoAcro figures as the
  AutoAcro quad. What separates them is not found; signal does not (the throw
  quad has the most satellites).
- So the finding above, that the M10's lag follows the dynamics, holds for
  two of five installations, not for the receiver. The models fitted on
  them make every non-lagging series worse (the AutoAcro quad from
  1.37 to 1.93-1.99 m/s rms), and the best model for those is no extra
  lag. A lag fixed in code, bit 8's 0.6 s or any other, is wrong for most
  of this fleet; one the EKF learns per vehicle is what the data supports.
- The AutoAcro quad still disagrees with GPS by a median 1.6 m/s at 6-8 g, but
  no lag reduces it, so that error is not lag-shaped.

### What goes with the lag (2026-12-18)

All 112 logs above, one row each (`tools/forensic/perlog.py`,
`summarise.py`), by flight controller (its unique id). The error is split
along and across the horizontal acceleration of the 0.3 s before: a
receiver lag shows along it, a heading error in the EKF (which the IMU
reference shares) across it. Inverted means the body's z axis pointing up
for 20% or more of the second before.

| Flight controller | Logs | Lag along at 3 g+ | Upright -> inverted (1.5 g+) | Across at 3 g+ | Compass per amp | sAcc p95 |
|---|---|---|---|---|---|---|
| MambaH743v4, analog VTX (the AutoAcro quad) | 85 | -0.02 s | -0.03 -> -0.00 s | 1.0 m/s | -1.3 mG/A | 0.55 m/s |
| MambaH743v4, digital VTX (the earlier AutoAcro quad) | 7 | -0.03 | -0.04 -> -0.03 | 0.6 | +0.9 | 0.34 |
| SmallFastDronev1 | 3 | 0.00 | 0.00 -> 0.00 | 1.4 | +0.5 | 0.67 |
| TBS_LUCID_H7 (the throw quad: the AutoAcro quad rebuilt) | 8 | +0.10 | 0.10 -> 0.20 | 1.2 | -1.7 | 0.44 |
| RPI_UAVFC (RP2350 quad) | 6 | +0.14 | 0.01 -> 0.12 | 2.3 | +4.7 | 1.07 |

- Inversion is not the cause: the analog Mamba quad spent 27-36% of its
  high-g time inverted (1,860 samples) with no lag, and across the 73 logs
  with 20 or more high-g samples the lag does not follow the share
  inverted (Spearman 0.00). On the two that lag, inverted samples lag
  about twice as much, as a receiver short of signal margin would.
- Nor is compass interference: the lag does not follow the compass's
  change per amp (-0.06); the throw quad's is the analog Mamba quad's.
  The RP2350 quad's coupling (4.7 mG/A) and its across-track error (2.3
  m/s at 3 g+) are a heading problem of its own.
- The lag follows the receiver's own speed accuracy at p95 (+0.42) and
  the compass field's spread (+0.30) more than satellites (+0.19) or HDOP
  (-0.15). The throw quad is the analog Mamba quad (the AutoAcro quad)
  rebuilt on a new flight controller with the same GPS module (Andy,
  2026-12-18), so the module is not it; the installation around it is. The
  digital Mamba quad, the earlier AutoAcro quad, is the one Andy knows for
  GPS noise, yet it shows no lag and the best reported speed accuracy
  here: the noise he sees is not this lag, or not in these numbers.
- Neither 4.7 nor master logs the M10's noise or jamming readings: 4.7
  logs `UBX1` from `MON-HW`, which the M10 does not send, and master parses
  `MON-RF` but does not request it.

## Widening the check by the receiver's speed accuracy instead (2026-12-18)

The lag went with the installation, not the receiver (above), so a fixed
0.6 s lag model is wrong for three of the five quads. The receiver's
reported speed accuracy goes with the lag (+0.42), and the fusion already
uses it as the GPS velocity noise. The innovation check does not, on
purpose ("we don't want the acceptance radius to increase with reported
GPS accuracy"), so a lag the receiver admits is still rejected.

Experiment `01993bdd2a` on branch `ekf3-gps-sacc-check-exp` (diff in
`tools/sacc_check/exp_master.patch`, ported to the SFD tree by
`exp_apply_topup7.py`) adds the speed accuracy squared to the check only,
never the fusion: bit 5 while the lag estimate exceeds 1 m/s (gated), bit 6
always. Replay A/B (`tools/sacc_check/run.py`, `score.py`) on the 109 logs
above, four arms each, the logged `EK3_OPTIONS` with the arm's bit:

`EK3_GLITCH_RAD` 0, as flown:

| Quad (logs) | Rejected: off / deweight / gated / always | Worst ratio: off / deweight / gated / always |
|---|---|---|
| Mamba-0035, analog (83) | 54 / 19 / 8 / 1 | 5.39 / 4.09 / 3.82 / 3.67 |
| Mamba-001F, digital (6) | 3 / 0 / 0 / 0 | 1.38 / 0.75 / 0.87 / 0.60 |
| SmallFastDronev1 (3) | 23 / 23 / 23 / 23 | 2.01 / 1.95 / 2.01 / 2.01 |
| TBS_LUCID_H7, the throw quad (8) | 34 / 8 / 8 / 4 | 1.86 / 1.78 / 1.40 / 1.40 |
| RPI_UAVFC, the RP2350 quad (6) | 21 / 4 / 3 / 0 | 15.2 / 1.37 / 1.25 / 0.74 |

At the default `EK3_GLITCH_RAD` 25 the order is the same (off / deweight /
gated: 46 / 14 / 9, 5 / 0 / 0, 23 / 23 / 23, 51 / 12 / 9, 17 / 2 / 0).

Velocity against a truth from the IMU, drift-corrected to the GPS over
+-4 s (`score_imu.py`), rms all / in the second after a 2 g moment, m/s, at
`EK3_GLITCH_RAD` 0:

| Quad | off | deweight | gated |
|---|---|---|---|
| Mamba-0035 | 2.719 / 4.609 | 2.728 / 4.658 | 2.720 / 4.609 |
| Mamba-001F | 2.440 / 1.912 | 2.456 / 1.994 | 2.440 / 1.912 |
| SmallFastDronev1 | 1.060 / 0.612 | 1.051 / 0.608 | 1.060 / 0.612 |
| TBS_LUCID_H7 | 0.678 / 2.224 | 0.699 / 2.301 | 0.678 / 2.224 |
| RPI_UAVFC | 0.340 / 1.152 | 0.344 / 1.137 | 0.340 / 1.152 |

- At `EK3_GLITCH_RAD` 0 a failed velocity check is fused anyway, and the
  scaling that path applies is recomputed away before the gain (Other
  checks), so a check-only change moves only the health figures there.
  The velocity moved in 4 of 112 replays (`vdiff.py`): by 0.2-0.4 m/s on
  three, and by 12 m/s vertically on a Mamba-0035 log after the pilot
  switched to RTL and disarmed in a 25 m/s dive, with the quad on the
  ground.
- At 25, where a failed check is not fused, gated against off moved the
  RP2350 quad's velocity from 0.332 to 0.322 m/s rms and the throw quad's
  from 0.703 to 0.683 m/s.
- The deweighting's extra fusion noise cost 1-4% in hard pulls on three of
  the five; the check costs nothing there.

SITL with the experiment (`imufault.py` with `AP_WORKTREE` at the
experiment, `tab_imufault.py`). SITL reports a speed accuracy of 0, which
the EKF floors at `EK3_VELNE_M_NSE` (0.3 m/s), so the gated and always
arms add 0.09 (m/s)^2 to the check while open, about what a real M10
reports in a hover. A first round, one run per cell, was read as noise
between arms; a second (`sitl2/`, two runs per cell, SITL's speed accuracy
units fixed and floored at 0.2 m/s) repeats to 0.01 s, so the differences
are the check's. Lane switch after an accel bias on IMU1:

| Bias (m/s/s) | off (r1 / r2) | gated (r1 / r2) | deweighting (round 1) |
|---|---|---|---|
| 2 | 1.38 / 1.39 s | 1.39 / 1.38 s | 1.38 s |
| 5 | 0.58 / 0.58 s | 0.78 / 0.78 s | 0.58 s |
| 10 | 0.38 / 0.38 s | 0.57 / 0.58 s | 0.78 s |
| 20 | 0.38 / 0.38 s | 0.38 / 0.38 s | 0.78 s |

A GPS velocity error the receiver admits, in a hover (`gpsverr.py`:
`SIM_GPS1_VERR_X` for 20 s, which SITL applies as noise of that amplitude
and reports as the speed accuracy; `tab_verr.py`), second round:

| Noise | Peak SV: off / gated / always | Drift: off / gated / always | Lane switches |
|---|---|---|---|
| 2 m/s | 0.70 / 0.70 / 0.18 | 0.2 / 0.2 / 0.2 m | none |
| 5 m/s | 1.75 / 1.75 / 0.46 | 0.1 / 0.5 / 0.5 m | 3 / 3 / 0 |

The gated check rejects in a hover as off does; the always arm accepts
the noise. The fusion weights an admitted error down by its accuracy
whether the check passes it or not, so the drift stays small: the 2.4 m
the always arm drifted in the first round came from SITL sending the
accuracy 10x too small (below). All three had "GPS Glitch or Compass
error" from the speed accuracy check.

Andy's choices (2026-12-18): replace the deweighting with the gated check,
one bit, and drop the stand-down after an accel clip with the AP_DAL clip
flag it needed. The IMU now only opens the gate; how much the check widens
comes from the GPS, so a clipping or faulty IMU widens it only by what a
good GPS reports. In the logs that carry the flag the hold closed the gate
on 46 GPS steps, all on the throw quad, with no rejection during one; the
AutoAcro logs predate the flag.

On the PR branch, on top of the flown commits (unflown, so not squashed):

- `7e8e755ca0` AP_NavEKF3: widen the GPS velocity check by its speed
  accuracy at high g. Bit 4 keeps its name for now.
- `157928abf0` Tools: the feature marker follows to
  `getGpsHighGCheckVar()`.
- `f38813aa32` autotest: the Replay case drops the clip and replays the
  flight again with the option off, requiring the velocity test ratio to
  differ (48 of 3286 steps).
- `2eefe06559` AP_DAL: the clip flag goes; AP_DAL is master's again.
- `6589687b45` fixup! of the first: the option's text keeps the warning
  that an IMU fault can delay a lane switch, with the SITL figures.

Checks: on the 32 of 37 logs a master-based Replay runs to the end (the six
RP2350 logs, the 20 AutoAcro logs tried, six SFD logs), `7e8e755ca0`'s bit
4 replays every XKF1 and XKF4 row and EKF message as the experiment's bit 5
(`eq`). The five it aborts on, the throw quad's four 2026-12-18 logs and one
SmallFastDronev1 log, need the SFD tree, and they are the ones with the clip
flag. SITL with the feature compiled out builds without warnings and with
no `GpsHighG` symbol. `test.Copter.Replay` passes; with
`getGpsHighGCheckVar()` returning at once it fails ("Option did not change
the GPS velocity check (0 of 3280 steps)").

Carried on the SFD beta for flight as topup8 the same day (bit 8 there).
Replayed with bit 8 on the 106 SFD-tree logs of the A/B, it matches the
experiment's gated arm on 104. The throw quad's 2026-12-18 logs 25 and 26,
the two with the clip flag set during clips, differ in 80 and 75 XKF4 rows,
where the hold had stood the check down: the velocity test ratio lower by
up to 0.24 and 0.32, under 1 either way, with the velocity and EKF
messages identical. So dropping the hold changed no rejection on the logs
that can show it.

Owed: see the end of "1.2 s, the rename and SITL's speed accuracy".

### The two constants (2026-12-18)

`GPS_HIGH_G_LAG_S` now sets how long the gate stays open after a
manoeuvre and `GPS_HIGH_G_MIN_ERR_MPS` when it opens. Swept one at a time
on the 32 logs above (`tools/sacc_check/run_sw.py`, Replays built with the
constant changed), counting logged XKF4 rows with SV >= 1, against the
share of armed GPS steps with the gate open, from the IMU velocity the
instrumented Replay printed (`gate_share.py`, all 112 logs):

| Quad | off | 0.3 s | 0.6 s | 1.2 s | 0.5 m/s | 2 m/s |
|---|---|---|---|---|---|---|
| Mamba-0035, SV >= 1 rows (17 logs) | 497 | 249 | 95 | 1 | 25 | 230 |
| RPI_UAVFC, SV >= 1 rows (6 logs) | 43 | 16 | 8 | 2 | 2 | 16 |
| Mamba-0035, gate open | - | 21% | 30% | 39% | 43% | 19% |
| Mamba-001F, gate open | - | 40% | 51% | 63% | 65% | 37% |
| SmallFastDronev1, gate open | - | 44% | 55% | 61% | 62% | 42% |
| TBS_LUCID_H7, gate open | - | 21% | 27% | 30% | 34% | 19% |
| RPI_UAVFC, gate open | - | 12% | 15% | 18% | 21% | 11% |

Mamba-001F and SmallFastDronev1 had no row at SV >= 1 on any arm. The
throw quad's four older logs had 775 on every arm, off included: master's
EKF does not reproduce those flights, and its check fails whatever the
option does. Mamba-0035's worst SV, 108, is the same on every arm.

Both constants are a smooth trade with no knee: a longer time constant or
a lower threshold clears more rejections and opens the gate more often.
The chosen values sit inside the curve with margin both ways, which is
all these logs show; 1.2 s clears nearly all the rest for about 3-12
points more of open gate. An open gate adds only what the receiver
reports, 0.3-0.6 m/s here, so about 0.09-0.36 (m/s)^2 on a base of about
0.1.

## 1.2 s, the rename and SITL's speed accuracy (2026-12-19)

Andy's choices after the sweep: rename the option, its define and the
Replay case away from "deweight", set `GPS_HIGH_G_LAG_S` to 1.2 s, and fix
SITL's speed accuracy in a PR of its own.

On the PR branch, on top of `6589687b45`, not pushed:
- `084bfa597f` AP_NavEKF3: `GpsHighGDeweight` becomes `GpsHighGVelCheck`
  and `EK3_FEATURE_GPS_HIGH_G_DEWEIGHT` becomes
  `EK3_FEATURE_GPS_HIGH_G_VEL_CHECK`. The SITL EKF3 objects disassemble the
  same but for 24 line-number constants, every one shifted by the two
  comment lines `6589687b45` added (the objects compared predate it).
- `6c7af1dd09` Tools and `ba49f75804` autotest follow; the Replay case is
  `GPSHighGVelCheck`.
- `7e1c2187d0` fixup!: 1.2 s with its reason, and "over 1.2 s" in the
  bit's text.
- `56ca12fd90` fixup!: the IMU-fault figures in the check's comment.
- `aaa2607387` amend!: the redesign commit's message, with the figures
  below.

A `git merge-tree` run of the autosquash order folds the fixups and replays
the three renames without a conflict, ending at the branch's tree. The
renames stay separate commits (STYLE-1).

Logged XKF4 rows with SV >= 1 on all 112 logs (`mk_cmb.py`,
`sw_count.py`): the SFD-tree logs on topup8 rebuilt at each constant
(bit 8, the PR's check), the RP2350 logs on the PR's own tree. The 0.6 s
counts match the experiment's gated arm row for row.

| Quad (logs) | off | 0.6 s | 1.2 s | off, radius 25 | 0.6 s, 25 | 1.2 s, 25 |
|---|---|---|---|---|---|---|
| Mamba-0035 (88) | 892 | 148 | 32 | 766 | 231 | 33 |
| Mamba-001F (7) | 20 | 0 | 0 | 29 | 0 | 0 |
| SmallFastDronev1 (3) | 46 | 46 | 46 | 46 | 46 | 46 |
| TBS_LUCID_H7 (8) | 131 | 24 | 9 | 205 | 29 | 9 |
| RPI_UAVFC (6) | 43 | 8 | 2 | 36 | 2 | 2 |
| All | 1132 | 226 | 89 | 1082 | 308 | 90 |

In the same count the old deweighting left 374 and 419, and the check
widened always 72 and 72. SmallFastDronev1's 46 are the same on every arm.

- Velocity against the IMU truth (`score_imu.py` on `cmb0`/`cmb25`): 1.2 s
  the same as 0.6 s and off at radius 0, where a failed check is still
  fused; at 25 the same as 0.6 s or better (TBS_LUCID_H7 0.678/2.224 m/s
  against 0.683/2.240, off 0.703/2.230), both better than off on Mamba-0035
  and RPI_UAVFC.
- EKF messages (`ekfdiff.py`): at radius 0, 7 fewer lane switches at 0.6 s
  and 8 at 1.2 s, which also drops two vertical velocity resets at rest;
  at 25, 8 and 9 fewer. One log gains two lane switches with either.
- The PR's Replay at 1.2 s reproduces the sweep's `t12` XKF4 rows exactly
  on two logs. `test.Copter.Replay` passes, the option now changing the
  test ratio on 142 of 3280 steps (48 at 0.6 s).
- Flash, copter against the merge base (`size_compare_branches.py`):
  MatekH743 +592 bytes, MatekF405 no change.

SITL at 1.2 s (`sitl12_run_all.sh`, the experiment tree at 1.2 s with
`sitl_sacc_patch.py`; off and 0.6 s are round 2's), lane switch after an
accel bias step on IMU1, two runs each:

| Bias (m/s/s) | off | 0.6 s | 1.2 s |
|---|---|---|---|
| 2 | 1.38-1.39 s | 1.38-1.39 s | 1.38-1.39 s |
| 5 | 0.58 s | 0.78 s | 0.79 s |
| 10 | 0.38 s | 0.57-0.58 s | 0.58 s |
| 20 | 0.38 s | 0.38 s | 0.38 s |

In a hover with a velocity error the receiver admits, the peak SV was 0.69
at 2 m/s and 1.74 at 5 m/s (off 0.70 and 1.75), drift 0.2 and 0.3 m, and
three lane switches at 5 m/s as off. The gate opens within a moment of a
manoeuvre or a fault whatever the constant, so 1.2 s only holds it open
longer after one, and neither test shows a cost for that.

SITL's fix, branch `sitl-ublox-pvt-sacc` off master `f6f7ff25ae`, not
pushed, no open PR covering it:
- `37b81c71e2` autotest: Plane's dead reckoning tests wait up to 40 s for
  GPS use after jamming, not 20.
- `feba99f5a0` SITL: `pvt.s_acc = d->speed_acc * 1000`. `c08d982c0c`
  (2024-04-30) filled it from NAV-VELNED's cm/s value, and the driver
  ignores NAV-VELNED once it has NAV-PVT.

Measured with the fix: Deadreckoning and DeadreckoningNoAirSpeed resume GPS
25.6 and 24.4 s after jamming stops, against 14.7 and 13.4 on master, so
the 20 s wait fails without the first commit. EKFlaneswitch,
PlaneDAATakeoffModeCarriedNoReaction, Copter GPSWeightedBlending and Rover
JammingSimulation pass on both; no other autotest sets a VERR or jamming,
the only ways SITL reports a non-zero speed accuracy.

Owed:
- A flight at 1.2 s: topup8 flies 0.6 s.
- The squash (a rebase grant), the PR description, a full `/pr-review`.
- The SITL PR's description and push.
- The behaviour autotest (an admitted error accepted in a dash, rejected
  in a hover and without the option), on top of the SITL fix.

## Self-review and the cap (2026-12-19)

A full `/pr-review` at `aaa2607387`: three Claude readers and three Codex
cold reads, verdict REQUEST CHANGES. The findings that drove changes:
nothing bounded the widening (three readers), the check repeated the
velocity test's vertical condition and could widen on a step fusing a
vertical placeholder, the option's text was untrue of the code, the
comments were too long, and the Replay case passed on any change of the
test ratio. Refuted: folding 1.2 s into flown code (neither the redesign
nor topup8 has flown), camelCase names (the file's), and the marker being
inlined (present on three H7 GCC builds, `nm`).

How often the gate is open where the GPS showed under 0.5 m/s/s for the
previous 4 s (`steady_gate.py`, the code's own leaky sum on the printed IMU
velocity): Mamba-001F 0.3% at 0.6 s and 12.4% at 1.2 s, its IMU showing a
steady 0.4-0.9 m/s/s the GPS did not; Mamba-0035 0.3% and 1.2%; TBS_LUCID_H7
and RPI_UAVFC 0%; SmallFastDronev1 8% at both, from one log open throughout.

New commits on the PR branch, after the renames, each measured:
- `463f2dd1fd` the widening moves into the velocity test and takes its
  axes (`imax`); the duplicate vertical condition goes; a fused vertical
  placeholder adds nothing; constants beside their use; comments trimmed.
  32 logs at both radii replay identically.
- `b8fedb6b3e` (with `c86a485cf9` and `30a967edab`) caps each axis at the
  lag error: north and east at `|lagErr.xy|^2`, down at `lagErr.z^2`, one
  shared gate. 112 logs: 93 and 105 rejected samples (89 and 90 uncapped),
  velocity unchanged. SITL with `sitl_sacc_patch.py`
  (`sitln2_run_all.sh`): lane switch 0.78 s at 5 m/s/s and 0.58 s at 10,
  hover peak SV 1.74 at 5 m/s.
- `d5704a1b3e` the feature marker becomes `updateGpsHighGLagErr`.
- `ea047cf954` the Replay case: higher on some samples, lower on none, the
  same in GPS-steady flight. Fails with the widening negated (98 lower) and
  with the gate removed (12 changed in steady flight); passes with 88-120
  higher.

Alternatives measured for the cap, Mamba-0035 rejected samples on the
SFD-tree logs at radius 0 / 25 (`port_variant.py`):
shared gate and full cap 36 / 48, separate horizontal and vertical gates
160 / 215, half the horizontal cap on each axis 73 / 85, both 168 / 223.
The cheaper-looking per-axis design costs four times the rejections.

Flash, copter against the merge base: MatekH743 +600, MatekF405 none.
Feature-off SITL builds clean with no `GpsHighG` symbol.

The squash was not done: the grant typed for the branch could not unlock
a rebase in the `ardupilot-rp2350` worktree from this session (the token
goes to that repository, the hook reads this one's), so it was revoked
unused and the squash and push are the user's. Pre-squash backup branch:
`pre-squash/ekf3-gps-manoeuvre-deweight-20261219-1036`.

## The corpus with the option forced on (2026-12-19)

The PR head as SFD topup9 (bit 8 there, the same code byte for byte),
replayed over the 1,058-log corpus the SFD refreshes use (copters, 30
planes, the AutoAcro logs and support logs of every kind), each log twice:
the high-g bit cleared and set, every other `EK3_OPTIONS` bit as logged
(`corpus_ab.py`, `corpus_score.py`, `calm.py`). With each log's own options
topup9 replays as topup8 on all 1,058.

- No replay failed or differed in exit status; 2 logs have no XKF4.
- The velocity test ratio moved on 616 of 1,056 logs. Logged rows at a
  ratio of 1 or more: copters 97,113 to 61,295; planes 1,293 to 666 apart
  from one log whose EKF is 42 m/s from its GPS in both arms (96,577 to
  98,777).
- Changes of primary (XKF4.PI): copters 1,383 to 1,301, more on 11 logs and
  fewer on 32; planes 641 to 600. Replay prints "lane switch" far more
  often than its primary changes (4,637 messages for 29 changes on one
  log), so the messages are no measure.
- Other EKF messages: 12 fewer compass switches, 11 fewer at-rest vertical
  velocity resets, 3 more ground mag anomaly yaw re-alignments, 1 fewer GPS
  yaw alignment.
- EKF velocity against GPS where both arms are within 5 m/s of it (812
  logs with GPS): identical on 768, better by 2% and 0.02 m/s on 21, worse
  on 4, the worst 1.02 to 1.12 m/s rms on a harmonic notch test flight
  whose primary changed 4 times with the option and never without. One of
  the four clips; the other three vibrate no more than logs it improves.
- The largest differences, up to 500 m/s, are logs whose EKF diverges or
  crashes in both arms.

More primary changes where lanes disagree suggested the lane score was
comparing ratios each lane widened from its own IMU's lag. A prototype
(`lane_score_prototype.patch`, not on the PR) keeps the score on the
unwidened ratio: each velocity check stores its variance over its variance
without the widening, and `errorScore()` multiplies the test ratio back by
it; everything else still reads the widened ratio.

- Corpus, bit 8 on with the prototype against off: rejections and every
  core's velocity exactly as without the prototype (the lane score only
  picks the primary). Copter primary changes 1,323 (1,301 without the
  prototype, 1,383 off), more than off on 6 logs instead of 11, fewer on 11
  instead of 32; planes 601. The logs with the most extra changes keep
  them (92 to 131, 29 to 49, 0 to 4), so they come from the widening
  changing each lane's estimate, not from the score: the hypothesis
  explains a few logs only.
- SITL (`sitllane_run_all.sh`): the IMU-fault lane switch is master's
  again, 0.58 s at 5 m/s/s and 0.37 s at 10 (off 0.58 and 0.38; the PR
  0.78 and 0.58). Hover with a 5 m/s admitted error: peak SV 1.74 as
  before.

So it removes the option's one measured safety cost, the lane switch
delayed by an IMU fault, at the price of a smaller fall in primary changes.
The EKF failsafe and `healthy()` still read the widened ratio.

On a plane the gate is open through any turn steeper than about 5 degrees
of bank at 1.2 s (derived, not measured).

## The lane score on the PR (2026-12-19)

The prototype as two commits on the PR head `3e2fb96f89`, after a Claude
reviewer and a Codex read: `423a16df60` AP_NavEKF3 and `4f16f49d66`
autotest, with `49881741c6`, `ed62238ca2` and `020758b683` folded in.
Pushed by Andy the same day as `9b6e0fa2ea` and `168080479d`, the same tree
as `020758b683`, with the PR description updated to match. The review changed three
things: the unwidened variance is summed directly rather than recovered by
subtraction (single precision), the stored factor defaults to 1 so a core
restart leaves master's score, and bit 4's text says the EKF failsafe, and
the lane switch Copter and Plane ask for just before it, still read the
widened ratio (Copter `ekf_check.cpp` calls `check_lane_switch()` one
iteration before the failsafe).

- The Replay case compares XKF3.ErSc, each lane's error score, between the
  flight and its option-off replay: within 1.1e-7 relative with the change,
  0.37 without it, and it fails then. It also requires widened samples whose
  live score the GPS terms set (52-55 in a run).
- A first attempt, a SITL flight timing the IMU-fault lane switch with the
  option off and on, could not tell the builds apart: the autotest airframe
  switches at 0.67-0.69 s either way. It also matched the harness's own
  logged progress text quoting "EKF3 lane switch" until it matched
  `EKF3 lane switch <n>` exactly. Dropped.
- SFD topup10 replays the corpus with the option forced on exactly as the
  prototype did, on all 1,058 logs.
- Flash, MatekH743 copter: 120 bytes smaller than the pushed head, 472 over
  master in all. On the SFD tree the same code costs 352 bytes on the H7
  boards; the compiler inlines differently there.

Lane changes at high g were looked at before deciding against suppressing
them: in the AutoAcro and SFD logs (247 primary changes with the option on),
32 came above 2 g by the velocity change over the second around them, 57 at
1-2 g and 158 below 1 g; the option took the total from 247 to 239 and left
the high-g ones as they were (32 to 34). On 12 of the 32 the new lane then
tracked GPS better over 3 s and on 7 worse. A gate on acceleration would
also key on the signal an IMU fault fakes (`lane_g.py`, `lane_g2.py`).

## AP-Review round 5 (2026-12-19)

The bot reviewed the pushed head `168080479d` with COMMENT: three should-fix
and four minor. No maintainer has commented. Answered in six commits
(`390f3ce67b` to `72fdc8e6f1`), pushed squashed as `af3eb7b44e` the same day
with the description from `pr_body_draft.md`, a comment on why the deweighting
was replaced, and a reply on the two findings left as they are. Squashed onto the same base as the local branch
`ekf3-gps-manoeuvre-deweight-squash`; the 23 commits are kept as
`pre-squash/ekf3-gps-manoeuvre-deweight-20261219-round5`.

| Finding | Answer |
|---|---|
| `coreBetterScore()` filters on `healthy()`, which read the widened ratio | fixed: `healthy()` reads the unwidened one |
| `realignYawGPS()` judges the yaw on the widened ratio (rated minor) | fixed, and it was the real one: see below |
| The cap does not bound a hard pull | true; the description and comment say so now, no limit added |
| The accuracy is the other receiver's after a GPS switch | not taken: master's fusion noise has the same mismatch; the description says it. The first draft said "for a moment", which is wrong from a poor receiver to a good one: the envelope has a 5 s time constant, so 10 m/s takes 11.5 s to fall below 1 m/s (the bot's point this round) |
| The Replay case's coverage | 90% of XKF4 samples compared, 100 steady ones needed, margin on SH |
| Bit 4's text | 1,056 to 400 characters |
| Squash | three commits, `5580edac22`, `bf12faaad0`, `af3eb7b44e`, the same tree as `72fdc8e6f1` |

The launch yaw. A plane's yaw is checked against its GPS course once after
launch and is taken as bad only with a velocity test ratio over 1. The launch
opens the gate, and the check completes on the fifth good call with the
widened ratio just under 1, so a bad compass yaw was taken as good.
`tools/launch_yaw.py`, plane-catapult with the compasses 90 degrees out, yaw
error 2-3 s after it flies:

| Reported accuracy | Option off | On, `168080479d` | On, fixed |
|---|---|---|---|
| 0.3 m/s | - | 1 | 1 |
| 1.0 | - | 77 | 2 |
| 1.5 | - | 66 | 2 |
| 2.0 | 1 | 60 | 1 |
| 2.5 | 2 | 53 | 2 |
| 4.0 | 4 | 67 | 5 |

(`sitl_sacc_patch.py` applied.) A good compass is not disturbed. It takes a
gentle launch: with full throttle as well as the catapult, 26 m/s/s against
14, the ratio passes 1 in time. `EK3GPSHighGLaunchYaw` uses the SBP2
receiver, which reports 0.7 m/s in master's SITL, at 10 Hz and with no
throttle; with throttle, at 5 or 10 Hz, it passes without the fix. It fails
without the fix (72-78 degrees, three of three) and with only that one
line reverted (70, two of two), and passes with it (2, ten of ten). With the compass still wrong, the yaw drifts back further
with the option on than off later in the glide (8 and 16 degrees against 3
and 5 at 5-8 and 12-18 s); not looked into.

The unwidened ratio is one method now, `unwidenedVelTestRatio()`, for the
score, `healthy()` and the yaw check. `tools/replay_same.py`, EK3_OPTIONS 16,
the head before against after: every XKF1, XKF3 and XKF4 row identical on 594
logs (8.3 million rows, lane choices included), and on 244 with the option
off. The control, option off against on, differs on 9 of 12. Its first
version missed the replayed XKF1 rows, as a message before them is shorter
than the old log's format says, and had to resynchronise.

`healthy()`'s case was not reproduced: no armed sample in the throw quad's
four flights of 2026-12-18 had the position and height checks failing
together.

No fixed limit on the accuracy: a passed sample can move the velocity by at
most the gate times the gain, which falls as the accuracy rises (state
variance 0.25: 1.94 m/s at 1 m/s reported, 0.71 at 3, 0.22 at 10). On 92
AutoAcro flights the worst accuracy reported above 3 m/s of ground speed was
1.5 m/s at the median, over 3.1 on 17 and over 5 on three, one of them a
reading of 503.

A quick review with two Codex reads: the audit found all five code and text
findings closed. The cold read's, checked against the source:
- `healthy()` also clears the position flags the failsafe reads. True, and as
  on master with the option off; `XKF4.SS` was identical on the 594 logs.
- `realignYawGPS()` runs on every EKF step, not once per GPS fix, so its count
  of five can be one fix, and it reads the ratio of the check before. Master's
  code, option or not; a separate upstream fix if wanted.
- The Replay case counted samples on the ground as steady flight, and the
  launch case would have passed with the compass fault not applied. Fixed.
- camelCase: not taken, it is the file's.

Flash, copter: MatekH743 +24 (496 over master), MatekF405 none. Without
`always_inline` the compiler made the method a call on MatekF405, 20 bytes
for an option that is not built there. Feature-off SITL builds clean with no
`HighG` symbol.

SFD carries the PR as bit 8 (topup10) without these fixes.

## AP-Review rounds 6 and 7 (2026-12-19, 2026-12-20)

- Round 6, COMMENT at `af3eb7b44e`, nothing blocking. Should fix: the
  widened ratio is also what `getVariances()` reports, and Copter's
  vibration compensation (`FS_VIBE_ENABLE`, on by default) compares it
  with 1, so with bit 4 a vibration offset that looks like a manoeuvre can
  delay that trigger. Minor: the Plane test's `[-1]` on an empty
  prelaunch list raises IndexError.
- Pushed `3df4f0cd91` on 2026-12-20: bit 4's text now says the option can
  delay the vibration failsafe, and the Plane test checks the list first.
  The ratio `getVariances()` reports is unchanged.
- Round 7, ACCEPT at `3df4f0cd91`. Still noted, and accepted as a
  separate PR's: after a GPS switch the accuracy is the other receiver's,
  as master's fusion noise is.
- On the SFD beta at `3df4f0cd91` from topup16 (2026-12-20).

## The deweighting, as it was until 2026-12-18

The extra GPS velocity standard deviation is the error a receiver lagging the
motion by a first-order 0.6 s time constant would show, a leaky sum of the
IMU's delta velocities (`e = e(1 - dt/0.6) + dv`), less 1 m/s, capped at
5 m/s, horizontal and vertical separately. Added after the vertical aliasing
check, only on steps where every axis the velocity innovation check tests
holds the GPS's velocity (the table under "AP-Review round 1"), not while a
reported clip (the active accel or its failover target) is within 3 s (five
time constants), and not while `badIMUdata`. Reported GPS innovation
variances include it. A clip time is forgotten on the first IMU frame more
than 6 s after it. Compiled where `EK3_FEATURE_GPS_MANOEUVRE_DEWEIGHT` is
set: boards with more than 1 MB of flash, SITL and Replay.

At `f95e0e7e35` (2026-12-11, after three pre-PR review rounds) the axis rule
was "only to GPS velocity observations and not when another source supplies
the other axes", the clip time was forgotten only on a GPS fusion step, and
there was no feature define.

Designs tried and dropped on the way, all on the replays below:
- a 4 g gate on accNavMag (the user's first choice): never fires;
- noise proportional to accNavMag, gated or not, with or without a hold:
  switches off as the pull ends, worst figure 1.39-1.80;
- the EKF's own velocity change over 0.5 s (first PR head `c95825bd57`):
  0.34 on the worst figure, but a GPS correction deweights itself and an IMU
  fault widens its own checks (round-one must-fix);
- IMU velocity change over a 0.5 s window with a 2 s time limit: the limit
  cut the deweighting at the peak of back-to-back figures (1.73).

## The problem

On the RP2350 Copter quad (u-blox M10, `GPS_NAVFILTER` 8, Airborne <4g),
AutoAcro's figures of 2026-12-11 (logs 29-32, `../32995/` and the alpha3
HISTORY.md) showed the GPS velocity lagging the EKF in every pull. In log 30's
float loop (6.4 g peak specific force) the velocity test ratio reached 1.62 and
tripped the applet's EKF/GPS watch over the top of the loop.

## Analysis (2026-12-11)

Replay (`--ekf-single`, alpha3 `06b958c3e6`'s EKF) reproduces log 30 to
7e-5 m/s velocity, 5e-5 m position and the logged resolution of innovations,
with identical test ratios. For the analysis Replay was made to log the EKF on
every update (a local change to `AP_DAL::handle_message`, not committed);
flight logs log it at 10 Hz on this quad.

`tools/gps_g.py` compares each GPS velocity sample with the replayed EKF at the
sample time less 0.12 s, binned by EKF3's own accNavMag (rebuilt from the EKF
velocity, 0.05/0.95 low-pass on a 100 Hz grid):

| accNavMag | n | median error | p90 |
|---|---|---|---|
| 0-1 g | 5751 | 0.20 m/s | 0.70 |
| 1-2 g | 219 | 1.07 | 2.77 |
| 2-3 g | 19 | 4.50 | 9.61 |
| 3-4 g | 10 | 6.76 | 12.43 |

- At equal acceleration, level and steep or inverted attitudes give the same
  error (3-5 g: 6.85 against 6.68 m/s), so it is not the antenna.
- Best-fit lag: 0.10-0.13 s below 1 g, 0.19-0.45 s in the figures, with 12-18
  satellites tracked throughout. Least squares above 1 g: error = acceleration
  x 0.158 s.
- Peak accNavMag in the figures was 3.6-4.0 g (unfiltered 4.8-5.5 g, specific
  force 5.6-6.4 g). A 4 g gate on accNavMag never fires.
- The error outlasts the acceleration: in log 30's pull it stays above 10 m/s
  for 0.5 s after accNavMag falls below 1 g, and the test ratio peaks then.

## Replay A/B (`tools/ab.py`)

Variants, all with `--parm EK3_OPTIONS=16`, logs 29-32:

| Variant | Log 30 SV (1.22, 1.62) | Logs 31-32 SV | Log 30 glitching | Log 29 max dV |
|---|---|---|---|---|
| baseline | 1.22 1.62 | 0.28-0.53 | 14.18 s | - |
| accNavMag > 4 g, 0.16 s x accel | identical to baseline | identical | 14.18 s | 0 |
| no gate, 0.16 s x accel | 0.38 1.39 | 0.09-0.31 | 6.18 s | 0.52 m/s |
| 1 g gate, 0.16-0.32 s x accel, hold 0-0.5 s | 0.35-0.38 1.78-1.80 | 0.12-0.39 | 6.18 s | 0.49-0.52 |
| velocity change over 0.4-0.6 s (scratch) | 0.10-0.35 0.31-0.38 | 0.03-0.36 | 6.18 s | 0.58-0.62 |
| the branch, cap 5 m/s | 0.34 0.34 | 0.06-0.15 | 6.18 s | 0.60 |

- Option off on the branch: all 1.3 million replayed EKF messages of the four
  logs byte-identical to the baseline replay.
- EKF velocity against the GPS shifted by each figure's best-fit lag (a truth
  proxy): 2.94 m/s rms baseline, 2.98 with the branch.
- Log 29 (Loiter) with the branch: velocity moved 0.15 m/s median, 0.57 p99,
  0.60 max while moving; agreement with GPS below 0.5 g unchanged (median
  0.215 m/s either way).
- Caps 5, 10, 20 and 50 m/s give the same figure ratios but for log 30's first
  figure (0.34 at 5, 0.17 at 10+); 5 keeps the most GPS authority.
- Log 30's 6.18 s of glitching and both height steps remain with every
  variant: gpsAccuracyGood also needs the receiver's reported speed accuracy,
  low-passed and peak-held with a 10 s decay, under 1.5 m/s, and it reported
  2.4 m/s. That moves GPS height to the baro (the ARCH-30/31 candidates).

## Final results (`f95e0e7e35`, replayed on alpha3's EKF)

| | Option off | Option on |
|---|---|---|
| EKF output against the flight's replay | byte-identical (1.3M messages) | - |
| XKF4.SV, peak in each of ten figures | 0.28-1.62 | 0.07-0.49 |
| EKF vs GPS at best-fit lag, rms in the figures | 2.94 m/s | 2.95 m/s |
| Loiter velocity change (log 29) | - | 0.12 median, 0.52 p99, 0.57 max m/s |
| Peak position ratio | 0.55 | 0.58 |
| Log 30 time flagged glitching | 14.18 s | 6.18 s |
| Attitude difference in the figures | - | up to 3.3 deg |

With `EK3_SRC1_POSZ` 1 (baro) the aliasing check fired once, at the same
instant (log 32, 173.0 s), with the option off and on; worst figure 1.68 ->
0.55. Time constant 0.5 s left the worst figure at 0.82, 0.7 s at 0.40.

## SITL fault tests (`tools/imufault.py`, `tools/imuclip.py`)

Copter SITL instance 1, hover at 20 m in GUIDED, step `SIM_ACC1_BIAS_X`:

| Bias | Lane switch, off | Lane switch, on | Lane 0 peak SV off / on |
|---|---|---|---|
| 2 m/s/s | 1.39 s | 1.36 s | 0.83 / 0.95 |
| 5 m/s/s | 0.58 s | 0.58 s | 4.93 / 3.05 |
| 10 m/s/s | 0.36 s | 0.77 s | 6.11 / 3.03 |
| 20 m/s/s | 0.36 s | 0.76 s | 2.84 / 2.83 |

No failsafe or mode change in any run. A 160 m/s/s bias for 1 s with
`LOG_REPLAY` 1 set the RISI clip bit in 4401 frames (835.0-846.0 s, VIBE Clip
11003); replayed with a trace, the deweighting was held off from 835.11 s to
848.92 s while lane 0's lag estimate read 11 m/s, then resumed.

## AP-Review round 1 (2026-12-12)

The bot reviewed `f95e0e7e35` with COMMENT and five findings
(https://firmware.ardupilot.org/Tools/APReview/DevCallReviews/PRReviews/ardupilot/ardupilot/35637/1.html).
All five were taken, folded into `30dad5fa97` and answered in the thread:

| Finding | What changed |
|---|---|
| With GPS XY and extnav Z the check tests a retained extnav Z the term then dilutes | per-step flags record which axes SelectVelPosFusion() loaded from the GPS; the vertical axis counts as tested on the check's own condition |
| No feature guard, +776 B on MatekF405 | `EK3_FEATURE_GPS_MANOEUVRE_DEWEIGHT` (`EK3_FEATURE_ALL \|\| HAL_PROGRAM_SIZE_LIMIT_KB > 1024`), a `build_options.py` entry and an `extract_features.py` marker; the DAL flag stays unconditional |
| No autotest enables bit 4 | `test.Copter.Replay` case GPSManoeuvreDeweight |
| The clip time expires only on GPS fusion steps | expired in readIMUData(), on every IMU frame |
| "low_drift ... on master in April 2026" is wrong | it was added and removed in one push: `6c6fe7a536` and `cd1806c101` were both committed on 2026-05-13, so no master build wrote it. Corrected in the commit message, the code comment, the description and this record |

The axis rule took three passes to get right, each Codex cold read finding
one more case. Where it ended up (derived from the source, not measured),
for a step that fuses GPS horizontal velocity:

| Vertical observation this step | Check tests vertical | Term |
|---|---|---|
| GPS, the delayed sample has it | yes | all axes |
| GPS placeholder (delayed sample lacks it) | yes, through a latched `extNav.useVel` | none |
| GPS placeholder | no | all axes; the vertical term lowers the placeholder's weight |
| External nav, fresh | yes | none |
| Nothing loaded this step (stale) | yes | none |
| Nothing loaded this step | no | horizontal only |

Review findings not taken:
- Use the delayed sample's `have_vz` when choosing to fuse GPS vertical
  velocity (fourth cold read). Master chooses on the newest sample's and fuses
  the delayed one, so for one buffer delay after a receiver starts reporting
  vertical velocity it fuses a placeholder. Changing that changes what master
  fuses with the option off; it is a separate upstream fix. The third cold
  read had called it a regression that the placeholder lost the vertical term,
  the fourth that it gained it; the table keeps the term, which can only lower
  the placeholder's weight against master.
- A board without the feature still logs bit 4, and Replay, which compiles
  every EKF3 feature, then applies it. Recorded in the PR description, not
  fixed.
- A clip at millisecond 0 of the 49.7-day `millis()` wrap is stored as 1, and a
  second frame in that millisecond reads it as expired, losing the 3 s hold.
  Not worth code.

Replay A/B of the heads (`tools/ab_heads.sh`, 2026-12-12): Replay built on
master `5e0714da7e` at `f95e0e7e35` and at the final code (tree of
`30dad5fa97`), each log replayed with bit 4 added to its `EK3_OPTIONS`. Every
replayed XKF1-XKF4 record identical: logs 29, 30, 31 and 32 (27144, 7956,
8768 and 9008 records) and the SITL clip log below (13512). An intermediate
head, `54f24038d3`, was identical too. Master's EKF does not reproduce these
flights (they were flown on alpha3), so this shows the two heads agree on
them, not what either does on the flight; that the alpha3 figures under
"Final results" also hold for `30dad5fa97` is inferred from it, not measured
on alpha3's EKF.

Autotest (`test.Copter.Replay`, GPSManoeuvreDeweight, at the final code): hard
pitch in Alt Hold with `EK3_OPTIONS` 16 and `SIM_ACC2_BIAS_X` 160 m/s/s; the
second IMU's flag was set for 432-480 frames (1.1-1.2 s) across runs, from the
first frame after the bias, and never after it was removed. The case checks
the flight log shows the flag clear before the bias, set under it and clear
a second after it, then that Replay matches. It went red three ways:
- the DAL never reporting a clip: no flag under the bias;
- the DAL always reporting one: flag set before and after the bias;
- Replay dropping the flag: check_replay failed on core 1 (the clipped
  IMU's lane), XKF2 and XKF3 first.

## Renamed (2026-12-12)

Andy chose `GpsHighGDeweight` over `HighGGpsLag` and `GpsAerobaticDeweight`,
to say the option is for the high g of aggressive flight: bitmask label
"Deweight GPS at high g", `EK3_FEATURE_GPS_HIGH_G_DEWEIGHT`, build option
`EKF3_GPS_HIGH_G`, `updateGpsHighGLagErr()`, `updateGpsHighGVar()` and
`getGpsHighGObsVar()`, Replay case `GPSHighGDeweight`, PR title "... at high
g". The six core members went into `struct { ... } gpsHighG` (`lagErr`,
`varNE`, `varD`, `velObsNE`, `velObsD`, `lastAccelClip_ms`), zeroed with
`gpsHighG = {}`, as Peter Barker prefers grouped members in a
substructure. The constants stay at class scope as `GPS_HIGH_G_*`, as an
unnamed struct cannot hold static members. The branch kept its name, as
the PR is tied to it.

`d768eba227` against `30dad5fa97`, Replay on master's EKF with bit 4 set:
every replayed XKF1-XKF4 record identical on log 30 (7956) and the SITL
clip log (13512). `test.Copter.Replay` passes with the renamed case; one
run before it failed in BodyOdom, which does not use the option
(`GLOBAL_POSITION_INT` not received within 1.1 s), and the rerun passed.
MatekH743 +796 bytes, MatekF405 +32. The round-one reply on the PR names
the option by its old name.

## Open

- Fly it on the RP2350 quad with `EK3_OPTIONS` 16, carried into alpha3,
  with `EK3_VEL_I_GATE` 500 and `FS_EKF_THRESH` 0.8 for a like-for-like
  with log 30 (the quad flew logs 31-32 with 1000 and 1.1, field-test
  settings to return to). 2026-12-18: carried on `alpha3-auto-acro` and
  flown in logs 34-35 at gate 500 but threshold 1.1 (above); the float
  loop alone at 0.8 is still owed. 2026-12-22: the head flew the display to
  move 13 in log 59, again at 1.1, its float loop at 0.42 (above).
- The PR description still says the check has not flown. 2026-12-23:
  corrected, and it now gives the harm at radius 25, the 2 sigma step tried
  and left out, and the two SITL weaknesses. The radius 0 result was posted
  on #35463 the same day.
- A hard flight on the throw quad with the option off, the like-for-like
  log 25 cannot give by Replay (above). 2026-12-22: not needed while it
  flies `EK3_GLITCH_RAD` 0: log 33 replays exactly, and with the option off
  its velocity is the flight's (log 26 the same on topup9's check-only
  version), so a flight with it off would fly the same estimate. It is owed
  only at a positive radius. 2026-12-22: log 34 is the first throw quad log
  where on and off part at radius 25, but its GPS was too poor to say which
  is better, so that still wants a hard flight with a good GPS.
- A Discord or Discourse note of the EKF fusion change.
- Two upstream fixes found on the way, separate PRs: the
  `EK3_GLITCH_RAD <= 0` path never bounds the update (below), and GPS
  vertical velocity is chosen on the newest sample's `have_vz` but fused
  from the delayed sample, so a placeholder is fused for one buffer delay.
  2026-12-22: the first is peterbarker's #35463, open with changes
  requested ("Flown at `3df4f0cd91`", above). This PR's description should
  say the option changes the estimate only where a failed check is not
  fused, which is a positive `EK3_GLITCH_RAD`, until that is settled.

- Why log 3 (`STAT_BOOTCNT` 25) runs off by 266 m at radius 25 with the
  option on ("At radius 25 the option can also do harm", above). 25 is the
  default radius, so this comes before merge.
  2026-12-23: found, the bad IMU test loses its evidence; the 2 sigma step
  is to go on the PR once SITL has tested it with a GPS glitch and an IMU
  fault in a manoeuvre.
  2026-12-23, later: tested, and held. It lets a GPS jump in after a small
  IMU error, so whether it goes on the PR is undecided. Not tested: a
  higher manoeuvre threshold for that step alone, which would open it less
  often.
- The option takes in more of a GPS velocity error the receiver half
  admits (SITL, 75 m against 41) and hides more of a horizontal IMU error
  (248 m against 194), with the step or without.
- 2026-12-23: the radius 0 path is settled by measurement as full weight
  ("Radius 0", above). What #35463 does about the dead scaling is
  peterbarker's to decide.

## Not covered

- Flight with the option on (2026-12-18: flown, above). Other receivers
  and dynamic models: the time constant and the 1 m/s floor come from one
  M10 on one airframe.

## Other checks

- `test.Copter.Replay` passes on the final code; `check_branch_conventions.py`
  passes; SITL and MatekH743 build with no warnings, and the first commit
  builds on its own (all at `f95e0e7e35`).
- At `30dad5fa97`: `test.Copter.Replay` passes with the new case;
  `check_branch_conventions.py` passes; the mechanical gate is clean; SITL
  with the feature on and off, MatekF405 and MatekH743 build with no
  warnings; the AP_DAL and AP_NavEKF3 commits each build on their own.
- Found in review, not this PR: the `EK3_GLITCH_RAD <= 0` path scales
  `varInnovVelPos` by the test ratio, but the fusion recomputes it as
  `P + R_OBS` before the gain, so that path never bounds the update (and the
  EKF3 playbook's account of it is wrong).
- Found in round one, not this PR: GPS vertical velocity is chosen on the
  newest sample's `have_vz` and fused from the delayed sample, so a
  placeholder is fused for one buffer delay after a receiver starts
  reporting it.

## 2026-12-18: carried on alpha3-auto-acro for flight

Cherry-picked cleanly onto `alpha3-auto-acro` (`ba40a91cab`, the restacked
alpha3 with the AutoAcro guided-control commits) with the other of #35637
and #35649, and pushed as `8346ad8e55`. On that base RPI_UAVFC Copter
builds with no warnings and SITL's `AbsorbFastYawCorrections` and
`Replay` (with its `GPSHighGDeweight` case) pass. Flown in logs 34 and 35
with `EK3_OPTIONS` and `FLIGHT_OPTIONS` bit 4 (16): "Flown with the option
on", above.
