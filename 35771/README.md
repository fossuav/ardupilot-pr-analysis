# EKF3: stop using flow the sensor reports as poor and seeing nothing

**Open as [#35771](https://github.com/ArduPilot/ardupilot/pull/35771)**,
opened 2026-12-21 from `andyp1per/pr-flow-blind-qtime`, stacked on
#33484 (`a0078290ef`). Head `89f55bc57f`. Record written 2026-12-21.

| commit | subject |
|---|---|
| `ec3245e50b` | AP_NavEKF3: stop using flow the sensor reports as poor and seeing nothing |
| `b8414af93c` | autotest: test that flow reported as poor and seeing nothing is dropped |
| `fcadef51e4` | AP_NavEKF3: navigate on the IMU after blind flow until the flow timeout |
| `89f55bc57f` | autotest: check blind flow is carried on the IMU to the flow timeout |

## Status (one line)

Flown on the SFD beta's refresh1 topup19 (`df1e89b8`) on a Q25-family
flow quad, two logs, 2026-12-21: the latch, the IMU carrying the filter
to the flow timeout and #34696's failover and restore all as designed.
The hover drifted more on the IMU than the Replay estimate below.

## What it does

A flow sensor in the dark reports poor quality and zero flow. Fused, that
holds the velocity at zero while the vehicle drifts, until the pilot moves
it and a lockout finds the disagreement. With `EK3_FLOW_QTIME` above 0
(default 0, off) and `EK3_FLOW_QMIN` set, a run of samples under
`EK3_FLOW_QMIN` and under 0.05 rad/s lasting `EK3_FLOW_QTIME` stops flow
fusion. The IMU then carries the filter to the 5 s flow fusion timeout,
and quality 10% over `EK3_FLOW_QMIN` for `EK3_FLOW_QTIME` brings flow back,
before the timeout or after it.

## Evidence

- SITL (tier 2), `EK3FlowBlindFailover`: flow dropped 0.4-0.6 s into the
  dark, aiding stopped 5.0 s later, flow back 0.8 s after the light; a 2 s
  dark keeps aiding. With the timeout forced at the latch the test fails
  ("aiding stopped 0.20 s"). Builds with `EK3_FEATURE_OPTFLOW_AGL_KF` 0.
- Replay (tier 1b), the throw quad's logs 22 and 27, 26 dark windows of
  zero flow at quality 20 written into the recorded flow: latch 0.50-0.54
  s in, the position kept to 5.02-5.56 s. Drift from the latch against the
  GPS lane, median and max: hover 0.23/0.39 m at 1 s, 0.48/0.52 at 2 s,
  0.66/0.89 at 3 s, 0.89/1.27 at 4 s; hard flight 0.75/1.89, 1.29/2.95,
  1.98/4.79, 3.04/6.31. The lanes' own disagreement is 0.22-0.62 m in the
  hover.
- Flight (tier 1), Q25-family quad, `EK3_FLOW_QTIME` 0.5, `EK3_FLOW_QMIN`
  42, `FS_EKF_ACTION` 4, `FS_OPTIONS` 64, indoors with the lights turned
  off. Replay of both logs through the flown build is exact.

  | | Measured |
  |---|---|
  | latch after the zero-flow run began | 0.50 s, every time (0.66-2.16 s after the quality fell) |
  | aiding stopped after the latch, four long darks | 4.97-5.00 s |
  | VALT after aiding stopped | 0.41-0.50 s |
  | Loiter back | after 1 s of hands-off sticks, three times; once refused, a battery failsafe being active |
  | lit flight under quality 42 with the flow measuring | 27 s, no latch |

- Drift on the IMU in that flight (tier 1, inferred: no position
  reference). After 3.7 s on the IMU in a hands-off Loiter hover the flow
  disagreed with the filter by 0.61 m/s once the light was back, and the
  filter moved its position 1.5 m in the second after the release.
  Larger than the throw quad's Replay hover (0.89 m median at 4 s).

## Tried and rejected

### A shorter `EK3_FLOW_QTIME`

The zeros fused before the latch could pull the velocity estimate to zero
while the vehicle still moves. Replay of the flight at 0.5, 0.3, 0.2 and
0.1 s (tier 1b), the filter's correction in the 1 s after release:

| | 0.5 | 0.3 | 0.2 | 0.1 |
|---|---|---|---|---|
| Loiter hover, 3.7 s dark | 1.54 m | 1.69 | 1.69 | 1.64 |
| VALT, drifting 0.4 m/s before the dark | 1.77 m | 1.48 | 1.28 | 1.08 |

In the hover a shorter time changes nothing: the error is the IMU's own.
At 0.1 a spell of zero flow in lit flight latched. 0.5 stays.

### Judging the run by most of each measurement's samples

In the flight one dark latched 4.9 s after the quality fell: hovering
still, the sensor sent a single non-zero reading (0.39-1.16 rad/s,
between zeros) every 0.4-0.5 s, and each restarts the run. Tried on
2026-12-21, after #35308 averages the samples between measurements: a
50 ms interval extends the run when most of its samples look blind.

- SITL (tier 2): a Lua script pulsing `SIM_FLOW_OFS_X` for one sample in
  25 at `SIM_FLOW_RATE` 100 in a dark; the test latched 0.40 s in, and
  with the every-sample rule failed (no latch in 10 s).
- The flight (tier 1b): that dark latched 2 s sooner, before the pilot
  moved; three others 0.1-0.3 s sooner.
- 104 fleet logs navigating on flow with `EK3_FLOW_QMIN` set (tier 1b):
  unchanged at `EK3_FLOW_QTIME` 0. At 0.5, 12 changed, all of the Q25
  family's sensor; at `EK3_FLOW_QMIN` 42 its 50 flow logs gained 6
  latches the old rule never took, in dim flight at quality 32-41, after
  at least one of which the flow followed the sticks; at the 60 those
  logs flew, most new latches were in lit flight.

Dropped. That sensor's flow is quantised at about 0.2 rad/s, so lit and
nearly still it reads exact zero most of the time, and one real one-step
reading every half second is what keeps the every-sample rule from
latching; a majority outvotes it. The dark's stray readings are mostly
larger, 0.29-1.7 rad/s, but the smallest is what a lit diagonal drift of
one step gives. A false latch in dim lit flight costs the position after
5 s; the miss costs a dark latch 1-2 s late. Not tried: treating a
reading as spurious only when it is too large to be one quantisation step
of real motion, which needs a threshold that holds for other sensors.

## AP-Review

- Round 1, COMMENT at `b8414af93c` (2026-12-21 10:42Z), nothing
  blocking. Should fix: a quality 0 frame skipped the 0.5 s gap check but
  refreshed the flow time, so a run could continue across a silence.
  Minor: the parameter text, XKF7 needing `EK3_OPTIONS` bit 3, `QMIN/10`
  rounding to 0, the MAVLink and MSP range finders' reading time, the
  single-axis reset with body odometry.
- Round 2, COMMENT at `89f55bc57f` (17:36Z), nothing blocking. Since
  round 1 blind-latched flow is no longer fused and the FVU text names
  both causes. Should fix: the quality 0 gap is still open, and
  `flowVelResetUnhealthy` is set before `flowBlindLatched` on the
  PX4Flow bus thread, so an EKF step between the two can stop aiding at
  once and leave it stopped until the quality recovers; set the latch
  first. Minor: a sample queued while blind can be fused just after the
  release when `EK3_FLOW_QTIME` is shorter than the fusion delay; the
  blind check runs only in relative aiding in flight and needs no
  `EK3_OPTIONS` bit 3 where the QMIN lockout's response does; one
  description bullet now describes only the poor-lockout latch; and the
  round 1 minors, still open.
- Neither round has been answered in the thread. The SFD beta flew
  `89f55bc57f` as it is (above).

## Open

- A lone non-zero sample in the dark still restarts the run.
- Lit, slow forward flight in the dimmest corner was not flown as a step
  of its own.
- Not this PR: near the floor the sensor reports zero flow at quality up
  to 58, and at or over `FLOW_ALT_MIN` it is fused, so the older lockout
  latch ends relative aiding at once on a touch of the floor.
