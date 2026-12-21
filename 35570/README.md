# PR #35570 - EK3: add option to notch filter gyro for prediction step

https://github.com/ArduPilot/ardupilot/pull/35570, by IamPete1, opened
2026-12-06, head `46008ec63a` on master `aad401c9e7`. An EK3_OPTIONS bit
(4 upstream) makes the EKF3 output predictor integrate delta angles taken
after the gyro harmonic notch, so the attitude the controllers fly on
carries less motor noise. Measurement fusion and the EKF's own states are
unchanged. The DAL logs the notched delta angle in RISI so that Replay can
run the option. For logs without it, Replay uses the raw delta angle.

Not our PR. It was ported onto the SmallFastDrone beta on 2026-12-07 to
decide whether SFD should carry it, and reviewed.

Head on 2026-12-08: `aebee79c7f`, the one SFD's topup6 carries; see
"On the SFD beta as topup6, 2026-12-08". *2026-12-21*: rebased and
inverted, head `6979fd9238`, on by default; see "2026-12-21: on by
default".

## SFD port, 2026-12-07

Branch `port/35570` (local, worktree `../port-35570`) on the beta at
`5876c40e1d`: the PR's seven commits, then `d05402c33a` (below), with the
head at `d05402c33a`. EK3_OPTIONS bit 4 is SFD's AGL KF velocity for velD,
and bit 5 meant that on SFD 4.7.0, so the option is on bit 7 (128). The
only conflicts were the EK3_OPTIONS docs and enum, and the autotest's
registration in 4.7's test lists. The test sets 128.

## Results (tier 1b and 2)

- SITL: EKF3NotchedOutputPredictor passes on the port. ANG roll/pitch noise
  above 30 Hz is 0.0418 deg with the option off and 0.0009 deg with it on.
- Replay of that log, which carries the notched fields: the port's Replay
  is bit-identical to the beta's until the option goes on at 78.69 s, the
  time of its PARM record and of the vehicle's own switch. From 80 s it is
  bit-identical to a Replay built with the option forced on. Over the first
  hover, forcing it on cuts the replayed XKF1 sample-to-sample roll change
  from 0.072 to 0.004 deg. check_replay.py fails on this log with the
  beta's Replay as well: records sit 40 ms apart from the first one, and
  none were dropped (DSF.Dp 0). The cause is not established, and it is
  not the port.
- Fleet Replay of the 1,054 logs of the #35550 sweep, none with the notched
  fields:
  - Beta against the port: the 1,050 that replay on both are bit-identical.
    One support log crashed the port's Replay (below).
  - With `d05402c33a`: 1,046 of 1,051 are bit-identical to the beta, and
    forcing the option on changes none of 1,052. The five that differ are
    4.3, 4.4 and 2025 support logs. The two checked log RISI instances 3
    and 4 in their first frame, which the beta writes past its array. On
    those two, neither build replays the flight faithfully: both are 6 to
    18 m/s rms from the vehicle's own EKF cores. An AutoAcro log that
    aborted on every build now replays.

## Found: unchecked RISI instance in the DAL

`AP_DAL_InertialSensor::handle_message(log_RISI)` indexes `_RISI` and
`pos` with the instance from the log. On master the RASI, RBCI, RBRI, RMGI
and RGPI handlers do the same; SFD's RISJ and RISK check theirs. One
corrupt record in a support log carries instance 181. The beta's Replay
survives that write. With this PR's larger RISI (51 bytes against 37) it
corrupts the heap, and Replay crashes at exit.
`d05402c33a` returns early on an out-of-range instance, as RISJ does. Not
#35570's bug. Offered upstream as its own PR covering all six handlers.

## Review, 2026-12-07

Posted
https://github.com/ArduPilot/ardupilot/pull/35570#issuecomment-7482117330
with the results above, plus four suggestions:

- +1 to AP-Review's 3-argument overload, which drops the AP_Mount and
  AP_NavEKF2 commits.
- State the cost with the option off: the accumulator runs on every raw
  sample of every IMU, and RISI gains 14 bytes per IMU per EKF update.
- AP_AHRS::update_state() moves the INS primary to the primary core's IMU,
  so the lane being flown always gets the notch. The secondary-lane
  inconsistency is only in the other cores' logged outputs.
- Comment why the notched path keeps the raw coning correction.

Earlier on the thread (2026-12-06), Andy asked for the option per core;
IamPete1 answered that it would only act with the notch on all IMUs, and
that a replay log allows the comparison. The results above bear that out.

## On the SFD beta, 2026-12-07

Added as refresh5 topup5 (`SmallFastDrone-4.7.3-refresh5-topup5`), promoted
to the beta at Andy's word: the PR's seven commits on bit 7, `95881faeeb` to
`621cdc5d5e`, then the bound as `7da9e83422`. The port branch's test commit
had also taken master's DynamicRpmNotchesESCMask out of the conflict block
(unregistered, and calling a helper 4.7 lacks). topup5's test commit does
not carry it.

The PR's first five commits do not build alone. The `get_delta_angle()`
signature change builds only once every caller has it, which AP-Review's
overload would also fix.

At `7da9e83422`, EKF3NotchedOutputPredictor (0.0419 -> 0.0008 deg), Copter
and Plane Replay, EKF3PrimaryIMUSwitch and the notch and rate-thread tests
pass. Flash is 630-800 bytes less free on SmallFastDronev1, MicoAir743v2
and TBS_LUCID_H7. Unflown; the SFD flight card has a hover that turns it on
mid-flight with LOG_REPLAY 1, for a Replay A/B.

## On the SFD beta as topup6, 2026-12-08

The SFD beta carries it as refresh5 topup6, on the PR's 2026-12-08 head
`aebee79c7f`, on bit 7, as bits 4 and 5 are taken there. The sections
below are what the SFD flights and Replay showed.

## Flights (tier 1)

Both on the SFD beta at `f5dcbedb` (code `362ecfb687`), which with
`LOG_REPLAY` 1 logs the notched delta angles in RISI.

- SFD-O4 log115 (3408138/768), 2026-12-08: a GPS acro with bit 7 clear.
- The throw quad's log21 (TBS_LUCID_H7, 3408138/109), 2026-12-08: a GPS
  Loiter of 253 s with bit 7 set from boot (`EK3_OPTIONS` 222), fast
  attitude logging on, and eight lane switches by #35366's switch. No
  attitude step and no EKF message that the option could explain.

Both airframes notch only the primary IMU (`INS_HNTCH_OPTS` without
bit 3), so the option changes only the primary core, and at a lane
switch the notches start on the new primary's gyro.

## What the option removes is small on these airframes (tier 1)

Integrating the primary IMU's logged delta angles, raw and notched,
gives the attitude noise the output predictor carries with the option
off and on. Roll and pitch rms above 30 Hz:

| Flight | Raw | Notched |
|---|---|---|
| log21, four hover windows, IMU0 or IMU1 primary | 0.0047-0.0065 deg | 0.0034-0.0056 deg |
| log115, Loiter, IMU0 | 0.0056 / 0.0040 deg | 0.0047 / 0.0033 deg |
| log115, acro, IMU0 | 0.0072 / 0.0079 deg | 0.0058 / 0.0070 deg |

About 10-20 % less, from about 0.005 deg. The SITL test
EKF3NotchedOutputPredictor reads 0.0431 deg off and 0.0008 deg on, so
SITL's motor noise does not represent these airframes.

The IMU that is not primary carries 2-3 times the primary's raw noise
above 30 Hz on both airframes (log21: 0.009-0.020 deg), and on log21 the
difference follows the switch from one IMU to the other. It is in the
raw delta angles, so it is not this PR's; not looked into.

`ANG` at 200 Hz on log21 reads 0.003-0.006 deg above 30 Hz with IMU0
primary and 0.009-0.016 deg with IMU1, more than the integrated gyro
carries, so with IMU1 primary most of its high band is not gyro noise
through the output predictor (not looked into). For a flight A/B of this
option the RISI integrals are the cleaner measure.

## Replay A/B (tier 1b)

Both logs replay as flown to float rounding through topup6's Replay.

- log115 replayed with bit 7 forced on: core 0's attitude moves by rms
  0.11 deg in the acro (max 1.26) and 0.15 deg in the Loiter (max 0.60),
  its velocity by at most 0.03 m/s and its position by 6 mm; core 1, on
  the IMU that is not notched, is identical. The difference grows with
  body rate (correlation 0.6): under 0.1 deg p95 below 150 deg/s, up to
  0.8 deg at 150-800 deg/s, about 1-2 ms of rate, as a delay through the
  notches would give (mechanism only, not measured).
- log21 replayed with bit 7 forced off: each core moves only while it is
  primary, rms 0.07-0.12 deg, p95 up to 0.31 deg, max 0.65 deg, velocity
  at most 0.014 m/s; here the difference does not scale cleanly with
  rate. Within 1 s of each lane switch, as the notches start on the new
  primary's gyro, the two differ by at most 0.07 deg.
- The EKF3 messages are the same in each pair.
- log115 ends in a crash: a spin with a gyro axis at its 2000 deg/s
  limit from 229.4 s separates the two attitudes by up to 103 deg before
  the e-stop. Neither attitude is valid there.

The attitude difference here is between XKQ quaternions, each
normalised, taken from the vector part of the relative quaternion.
`2 acos(dot)` of the logged float32 values reads a floor of 0.02-0.045
deg on identical attitudes, which a first pass took for a difference.

## Open

- A flight with it on, then a Replay A/B of that log. Done 2026-12-08:
  log21, "Replay A/B (tier 1b)" above.
- #33478 also takes EK3_OPTIONS bit 4 upstream; whichever lands second
  moves.
- The DAL instance bound as an upstream PR.

Per-log detail, with the log names, is in the private analysis repo.

## SFD-O4 logs 119, 120 and 124, 2026-12-11 (tier 1 and 1b)

On the SFD beta at `7cf9f97f` (code `362ecfb687`). log119 (3408138/775)
flew two GPS Loiters with bit 7 clear; `EK3_OPTIONS` went to 222 after
them, so log120 (3408138/776) and log124 (3408138/782) flew it from boot,
with the flow lane primary for 148 s and 57 s. The switch in the air
that the flight card asks for has not been flown. No attitude step and
no EKF message that the option could explain. Each log replays exactly
as flown, and the A/B moves only the primary core, as on log21:

| Replay | Core | Attitude rms (roll/pitch/yaw) | Max | Velocity max |
|---|---|---|---|---|
| log119 with bit 7 on | 0 | 0.05 / 0.05 / 0.04 deg | 0.45 deg | 0.008 m/s |
| log120 with bit 7 off | 1, while primary | 0.10 / 0.09 / 0.03 deg | 1.26 deg | 0.019 m/s |
| log120 with bit 7 off | 0, while primary | up to 0.10 deg | 0.88 deg | 0.020 m/s |
| log124 with bit 7 off | 1, while primary | 0.06 / 0.10 / 0.05 deg | 0.79 deg | 0.012 m/s |

Figures are for the flights; log119's first ends in a fall from 4.9 m,
left out. The EKF3 messages are the same in each pair. The RISI noise
integrals were not taken on these logs.

## 2026-12-08 (late): IamPete1's next head, `d9af1ff0b7`

IamPete1 force-pushed `d9af1ff0b7` at 2026-12-08 22:20 UTC, after the SFD
beta's topup6 had taken `aebee79c7f`. Rebased onto master `9eebb3a8b2`,
nine commits. Range-diff: "defer param changes until the end of a frame"
now applies the held changes early when its 16-entry buffer is full, so the
order is kept. That is AP-Review's open should-fix at `aebee79c7f` (a 17th
PARM in one frame applied ahead of the held ones). Two commits move from
the "Tools: Replay:" prefix to "Replay:". The rest are patch-identical.
Replay only, so the firmware is unchanged; the beta still carries
`aebee79c7f`'s version until its next refresh or topup. Derived from the
range-diff, not run.

## 2026-12-18: the throw quad's log22 on topup7, bit 7 from boot (tier 1b)

The throw quad (log22, 3408138/124) on the SFD beta's 4.7.4 refresh1
topup7 (`3e6a4e1e`), `EK3_OPTIONS` 478, which has bit 7, from boot, its
GPS lane and a flow lane on separate cores and five switches between
them in Loiter. The log replays exactly. Replay with bit 7 off (350)
moves the attitude by at most 0.27 deg (rms 0.01-0.02) and the velocity
by 0.007 m/s, core 1 only from its first switch to primary, as on log21:
the notches run on the primary IMU. The switching on in the air is still
owed (SFD flight card F5).

## 2026-12-21: on by default, `6979fd9238`

IamPete1 rebased the PR and inverted the option (comment of 03:00Z):
"EK3: notch filter gyro for prediction step (with option to turn off)".
The output predictor now integrates the notched delta angle by default
on every vehicle with a harmonic notch, and `EK3_OPTIONS` bit 4 upstream
turns it off. New on top of the earlier commits, rebased:

| commit | subject |
|---|---|
| `849ada3efc` | AP_DAL: move notched delta angle in RISI for packing removing the need for padding |
| `36dd4e8997` | Replay: move to using format to check for notched gyro in RISI |
| `88ebf71c60` | AP_NavEKF3: invert gyro notch option to enable by default |
| `6979fd9238` | Tools: autotest: copter: update test for inverted EK3 gyro notch option |

AP-Review COMMENT at `6979fd9238` (03:45Z), nothing blocking: the title
and description still describe an opt-in option; `replay_ekf3_mismatches`
passes if Replay drops a whole message type; the coning approximation is
now the default path.

What it means for SFD (not carried yet; the beta has `aebee79c7f`, off
by default on bit 7):

- Taking this head turns the notched predictor on for every SFD airframe
  unless the beta keeps it opt-in: the inversion has to be ported onto
  bit 7 or the beta's meaning of the bit kept, a decision for the next
  topup. The flights and Replay above were all with the option set by
  choice, on two airframes (SFD-O4 and the throw quad); none says what
  on-by-default does on an airframe nobody chose it for.
- RISI's layout moves (`849ada3efc`), and Replay now detects the notched
  field from the message format. Logs written by the beta's current
  layout need checking against the new Replay before any corpus A/B.
