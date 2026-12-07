# #32995 alpha2 flights, 2026-12-05: the flight wing on Plane `8d7e3988`

Five logs from the flight wing "Chupito" (RPI_UAVFC board `81104608`).
It flew Plane on `8d7e3988`, the alpha2 head the Copter quad flew the same
day (`bench-2026-12-05.md`): #32995 at `dddd252319` with ChibiOS
`91406f49`. These are the first Plane flights on the port (`STAT_FLTCNT` 0
at log 44's start), and so the first flights of:

- OneShot on RP2350 (the elevons);
- output 8 at function 0 leaving the buzzer its PWM slice;
- Plane's SRAM placement;
- a Lua script on this build, which has #35513's flash images on.

The port ran cleanly in every flight. The last launch crashed. Plane's
fixed-wing pitch controller drove it into the ground after a near-vertical
hand launch: its input shaping, upstream `7e7960e032`, was reset during a
moment the controller took for inverted flight. The shaped pitch target
then overshot to -67 deg. Upstream master `50199ec623` (2026-12-05) has
the same code.

The setup:

- Motor on output 1, DShot600, bidirectional (`SERVO_BLH_BDMASK` 1).
- Elevons on outputs 3 (left, function 77) and 5 (right, 78, reversed),
  OneShot (`ONESHOT_MASK` 20).
- `SERVO8_FUNCTION` 0.
- No compass (`COMPASS_USE` 0) and no airspeed sensor. The EKF takes its
  yaw from GPS velocity in flight; DCM flies until then.
- `SCHED_LOOP_RATE` 200 (50 on `a600ccc8` in November).
- `SCR_ENABLE` 1 with `SCR_HEAP_SIZE` 81920, running
  `crsf-calibrate.lua`.
- Takeoff: `TKOFF_THR_MAX` 70, `TKOFF_LVL_PITCH` 25,
  `TKOFF_THR_MINACC` 15.
- Pitch loop at its defaults: `PTCH2SRV_TCONST` 0.5, `PTCH_RATE_P` 0.04,
  `I` 0.15, `FF` 0.345, `PTCH2SRV_ACCEL` 500. Untuned.

`STAT_BOOTCNT` was 119 in log 48 and 120 in the download session. Logs
are MAVProxy downloads named by their number on the card. Times are
`log_extract.py`'s, seconds from the first message.

## Logs

| Log | What | Outcome |
|---|---|---|
| `log44.bin` | Armed at log start, FBWA (a moment of CIRCLE at 100.7 s), disarmed 146.4 s | Up to 50.7 m and 23.6 m/s. Landed at 133.6 s, 209 m/s/s peak |
| `log45.bin` | Armed at log start, FBWA, disarmed 131.1 s | Up to 70.0 m and 35.8 m/s. Landed at 115.0 s, 129 m/s/s peak |
| `log46.bin` | TAKEOFF 19.7-58.5 s. Accel triggers at 26.81 and 29.29 s, held at 75 and 84 deg nose-up | "Bad launch AUTO" both times. Never left the hand: 2.2 m, 1.9 m/s at most. Disarmed 64.9 s |
| `log47.bin` | TAKEOFF 6.6-23.8 s. Triggers at 12.65 and 18.45 s, held at 81 and 80 deg | "Bad launch AUTO" both times. Thrown with the motor at idle; hit the ground at 20.2 s (246 m/s/s) and lay inverted to 24.4 s. Disarmed 28.1 s |
| `log48.bin` | `FLIGHT_OPTIONS` 4, so the takeoff attitude check is off. Boot at 0 s, EKF origin 18.5 s, armed 105.7 s. First TAKEOFF triggered at 121.08 s from a hold at up to 81 deg; levelled off at 18 m; FBWA to 93.6 m and 35.8 m/s; landed and disarmed 288.4 s. Re-armed 454.3 s; second TAKEOFF triggered 463.68 s from a hold at up to 86 deg | Crashed at 467.2 s, 3.5 s after the trigger (section 2) |

The card's log list (`ft_logentry.py`) has nothing after log 48, and
`STAT_BOOTCNT` rose by one, for the download session. So nothing rebooted
in the air: a watchdog reset would have counted a boot and started a log.

## 1. The port

`ft_planehealth.py`, armed windows:

| | Log 44, 10-146 s | Log 45, 10-131 s | Log 48 flight, 121-288 s | Log 48, disarmed 300-450 s | Log 48 last launch, 463.7-467.2 s |
|---|---|---|---|---|---|
| Main loop | 200 Hz, no long loops, `MaxT` 5.05 ms | 200 Hz, none, 5.05 ms | 200 Hz, none, 5.05 ms | 200 Hz, none, 5.54 ms | 200 Hz, none, 5.03 ms |
| `PM.Load` | 22.3-23.2% | 22.5-23.7% | 22.7-25.6% | 22.8-24.2% | 25.2% |
| Free memory | 81,760-81,840 B | 81,872 B | 86,536 B | 86,536 B | 86,536 B |
| ESC telemetry | 77 Hz, errors mean 0.01%, max 2.4% | 94 Hz, 0.03%, 0.8% | 74 Hz, 0.03%, 0.8% | 80 Hz, 0.06%, 1.3% | 85 Hz, 0.01%, 0.0% |
| Log and UART drops | none | none | none | none | none |

`PM.InE` and `ErrL` were 0 throughout, and MCU temperatures were
17.6-30.0 degC. The OSD thread had the least stack free: 96 of 1504
bytes, as on the quad.

Both OneShot elevons moved across their ranges in every flight: output 3
from 1006 to 2006 us and output 5 from 1027 to 2004 us. The wing
answered them: pitch and roll followed the demands in FBWA, and
section 2's elevator commands show in its rates.

The boot banner, "RCOut: DS600:1-2 OneS:3-6 PWM:7", leaves output 8 out of
every group and has no ", buzzer off". So output 8 at function 0 left the
buzzer its slice. Whether the buzzer sounded is not in the log.

**2026-12-07:** Andy reports the buzzer sounded in these flights, so
output 8 at function 0 leaves a working buzzer in flight. It is the
add-on module with its own switch (alpha2's `Tools/RP2350/HISTORY.md`,
2026-11-27, later).

Scripting:

- `crsf-calibrate.lua` was loaded (its contents are in the `FILE` records)
  and ran: "CRSF: Built menu 'Calibrate'" at boot in the download session.
- `SCR_DEBUG_OPTS` was 0, so the log does not say whether it ran from
  #35513's flash image.

#35410 changes how OneShot widths are written and triggered, a path this
wing ran in Plane's main loop. Its rate-thread part needs OneShot motors
on Copter or QuadPlane, and has run only on the bench.

## 2. The crash: the pitch target overshot to -67 deg

The wing was held near vertical in both of log 48's launches: 48-81 deg
in the 1.5 s before the first trigger, 67-86 deg before the second.

- TAKEOFF's attitude check refuses 45 deg or more (`ArduPlane/takeoff.cpp`).
  It refused logs 46 and 47's launches.
- Log 48 has `FLIGHT_OPTIONS` 4, which disables that check (bit 2, "Disable
  attitude check for takeoff arming"); logs 44-47 had 0. So both of log
  48's launches were accepted as held.

`ft_launch.py` shows the attitudes against each other. DCM (`ATT`, the
active AHRS until the EKF aligned its yaw at 466.3 s), the EKF (`XKF1`)
and the secondary AHRS (`AHR2`) agree on pitch throughout. The wing did
pitch as logged.

`ft_tail.py` and `log_extract.py compare` on `ATIS`, `PIDP` and `AETR`,
second launch:

| Time | Pitch | Demand (`NavPitch`) | Shaped target (`ATIS.pAng`) | Target rate (`pVel`) | Elevator (`AETR.Elev`) | Height, speed |
|---|---|---|---|---|---|---|
| 464.81 s | 85 | 3 | 18 | -9 | -4500 | -0.5 m, 0.4 m/s |
| 464.96-465.36 | 85 to 78, `ATT.Roll` -93 to -128 | 0 | 0 | -170 to -155 | +4500 | |
| 465.41 | 86, roll -46 | 1 | -4 | -170 | +4500 | |
| 465.71 | 58 | 20 | -50 | -117 | -4500 | 1.9 m |
| 466.01 | 33 | 20 | **-67** | 2 | -4500 | 3.9 m, 4.7 m/s |
| 466.31 | 3 | 20 | -55 | 60 | -4500 | 5.8 m |
| 466.51 | -14 | 20 | -45 | 66 | -360 | 6.1 m, 12.5 m/s |
| 466.81 | -24 | 20 | -26 | 57 | +1866 | 4.4 m |
| 467.21 | -19 | 20 | -7 | 38 | +2075 | -0.4 m, 20.4 m/s, log ends |

Mechanism, from `libraries/APM_Control/AP_FW_Controller.cpp`
(`run_angle_control()`) and `AP_PitchController.cpp`. This part is derived
from the source; the shaped target's values in the table are measured.

- `is_inverted()` is `|roll| >= 90` on the Euler roll. Near 90 deg pitch,
  Euler roll is ill-conditioned, and DCM read -93 to -128 deg while the
  wing pointed up. The EKF read -18 to -125 deg over the same seconds.
- When inverted, the pitch controller applies no rate limits, so it skips
  input shaping. Every step it calls `reset_input_shaping_deg()` with the
  demand as the target angle and `angle_err / tau` as the target rate:
  (0 - 85) / 0.5 = -170 deg/s.
- `run_axis_rate_control()` also negates the rate demand when inverted,
  which is the +4500 elevator for those 0.4 s.
- At 465.41 s the roll fell below 90 deg and shaping resumed from that
  state: target at the demand, moving at -170 deg/s. It is limited to
  `PTCH2SRV_ACCEL` 500 deg/s/s and a jerk of accel/tau, 1000 deg/s/s/s.
  So it took 0.6 s to stop, 67 deg below the 0 deg demand it was reset
  to and 87 deg below the 20 deg demand that followed. Then it returned at
  up to 66 deg/s.
- The angle loop chased that target. The elevator was at full down until
  466.3 s, as the wing came through level at 9-12 m/s by GPS with the
  target still at -55 deg. It began to pull up only at 466.5 s, at
  -14 deg and 6 m.

So the pitch controller commanded the dive.

- **Not the estimate:** the three estimators agree on pitch.
- **Not the servos:** the OneShot elevons moved as commanded, and the
  wing pitched as the elevator demanded.
- **Not the motor:** the motor held 70% to the end.

`ft_shapescan.py` finds the same reset wherever the roll crossed 90 deg
while the wing was held up:

| Log | Reset while held | Shaped target below the demand afterwards |
|---|---|---|
| 46 | 26.54-26.94 s and 29.97-31.00 s, pitch 85 on leaving | 85.8 and 86.4 deg |
| 47 | 18.07-18.69 s, pitch 84 | 84.8 deg |
| 48 | 464.95-465.39 s, pitch 86 | 86.9 deg (the table's -67 deg against a 20 deg demand) |

In logs 46 and 47 the refused launches kept the motor at idle, so nothing
followed the target.

Log 48's first launch did not cross 90 deg: DCM's roll peaked at -57 deg.
The shaped target stayed at 16-19 deg. It still came close:

- The pitch fell to -3 deg 2 s after the trigger.
- The baro height came back to -0.7 m at 124.3 s, launch height, at
  26 m/s.
- Only then did it climb away.

Untuned default gains held near vertical do not make a clean pull-out
either.

## 3. Other findings

- "Bad launch AUTO" is sent on every loop while the check fails, with
  no rate limit: 192 messages in logs 46-47, every 5 ms. The "Timeout
  AUTO" beside it in `takeoff.cpp` waits 2 s between messages.
- The download session, 15:03-15:09 UTC on the bench indoors, repeated
  "PreArm: AHRS: EKF3 Roll/Pitch inconsistent 43 deg" (`ft_tlogatt.py`).
  - The wing was resting at 43 deg of roll: DCM read -43.3 deg against
    -43.4 deg from the accelerometer alone.
  - The EKF read 0/0 with status flag 1024 (not initialised).
  - Plane's EKF3 does not initialise without a 3D GPS fix
    (`InitialiseFilterBootstrap()`, derived from the source), and the
    session had none.

  So the message reports an EKF that never started, not damage. The IMU
  agrees with gravity after the crash.
- Log 48 ran 14:00:57-14:08:36 UTC by GPS time (`ft_clock.py`). The
  telemetry log covers only the download session, an hour later.

## 4. The tune, analysed 2026-12-06: trim, not gains

Logs 44, 45 and 48 flew Plane's default rate gains, and
`ChupitoTune.param` beside the logs holds the same values:

| axis | P | I | D | FF | TCONST |
|---|---|---|---|---|---|
| roll | 0.08 | 0.15 | 0 | 0.345 | 0.5 |
| pitch | 0.04 | 0.15 | 0 | 0.345 | 0.5 |

The wing has no airspeed sensor. Its speed scaler comes from the AHRS's
synthetic airspeed (`AETR.SS`, 0.43-1.30 in flight from the 5th to the
95th percentile, `SCALING_SPEED` 15).

`PIDR` and `PIDP` are logged at 100 Hz in logs 45 and 48, and at 25 Hz in
44. Airborne FBWA time: 77 s in log 44, 80 s in 45, 149 s in 48.

### FF is right

`ft_ratetune.py` replays the FF estimate of `AP_AutoTune` over the FBWA
manoeuvres:

- An event starts when the 4 Hz-filtered target rate passes 0.4 x
  min(attitude limit / TCONST, 120) and the attitude error exceeds 30% of
  the limit. That is 36 deg/s in roll and 16 deg/s in pitch.
- Each event's FF is the peak 0.75 Hz-filtered surface command, without
  I, divided by the peak 0.75 Hz-filtered rate times the scaler.

It also fits FF by least squares over every airborne sample with real
rate.

| | roll | pitch |
|---|---|---|
| events, log 44 (25 Hz) | 6, median 0.413 | 7, median 0.623 |
| events, log 45 | 8, median 0.339 | 8, median 0.617, raised by events whose peak rates were 1-7 deg/s |
| events, log 48 | 11, median 0.356 (IQR 0.336-0.492) | 21, median 0.361 (IQR 0.314-0.457) |
| least squares, logs 44 / 45 / 48 | 0.289 / 0.300 / 0.301 | 0.429 / 0.383 / 0.341 |

The flown 0.345 sits in the middle on both axes.

### The trim is wrong

In level FBWA flight the integrators carried the wing's trim
(`ft_ratetune.py`):

| | log 44 | log 45 | log 48 |
|---|---|---|---|
| roll I, deg of the +-45 output | +22.2 (7 s) | +24.0 (7 s) | +24.2 (31 s, SD 0.7) |
| pitch I, deg | +17.7 (10 s) | +11.5 (5 s) | +10.2 (18 s) |
| ground speed in level flight | about 16 m/s | 20-23 m/s | 17-20 m/s |

The elevon mixer gives left = (elevator - aileron) x 0.5 and right =
(elevator + aileron) x 0.5, with the right elevon reversed. From log
48's means it puts the elevons at 1389 and 1331 us. `RCOU` in level
flight read 1388 and 1333 (`ft_trimfit.py`). The trims are 1459 and
1532, so the right elevon flies about 200 us off its trim.

- **Not motor torque.** The roll part is there at 0% throttle: in log
  48's level glide the right elevon sat at 1336 us at 0-20% throttle and
  1322 us at 20-50%. It is the airframe.
- **Pitch trim falls with speed:** 17.7 deg at about 16 m/s, 10-11 deg
  at 19-20 m/s.

What it costs: the integrators start from zero at each launch. After the
FBWA hand launches, with no roll demanded (`ft_launchtrim.py`):

| | 2 s after | 3 s after | roll I at 8 s |
|---|---|---|---|
| log 44 | roll -18.1 deg | -20.1 deg | +20.5 deg |
| log 45 | -10.5 deg | -28.4 deg | +21.2 deg |

Log 48's TAKEOFF is not comparable. The wing was near vertical, where
Euler roll folds, and its integrators were held at zero.

The right elevon, flying at about 1330 us, has 324 us left toward
`SERVO5_MIN` (1006) against 676 us the other way. Logs 44 and 45 drove
it to 1027 and 1029 us.

### Proposal, not applied

The best fix is the linkages. Set the right elevon where 1330 us puts
it, and the left where 1390 us puts it, with each servo's trim back near
its centre. Then fly a few minutes of level FBWA with `SERVO_AUTO_TRIM`
1, which moves each trim 1 us every 0.5 s.

Auto-trim cannot do the whole job alone. It only moves a trim within
40-60% of the servo's range (`SRV_Channels::adjust_trim()`), and 1330
us is at 32%.

Electronic alternative: put the trims at the level-flight positions,
and keep each elevon's travel symmetric about its new trim. ArduPilot
scales trim-to-MAX and MIN-to-trim separately, so asymmetric travel
makes a command move the elevon different distances either way. It
costs the one extreme the right elevon was given, 1718 us in log 45;
99.5% of its samples were at 1403 us or below.

```
SERVO3_TRIM 1390
SERVO5_TRIM 1330
SERVO3_MAX 1774
SERVO5_MAX 1654
```

The trims suit 18-20 m/s, from the pitch trim above.

Leave FF as it is.

P and D are low, and need `AUTOTUNE` once the trim is fixed:

- There is no oscillation: `Dmod` never fell below 1, and the rate
  error's spectral peak is at 0.6-1.4 Hz, the manoeuvres.
- P's mean contribution is under 1 deg against FF's 2.8-5.7 deg.
- Roll rate error RMS is 12.7-23.3 deg/s against demand RMS
  15.3-26.1 deg/s.

`AUTOTUNE_LEVEL` is 8, which sets TCONST 0.2 and the rate limit to 120
deg/s, from the 0.5 flown. Level 6 keeps 0.5 and 75 deg/s for a first
pass.

### Measured and rejected

| change | argument for | what was found | why not |
|---|---|---|---|
| Set P from a fitted roll and pitch model (first order plus delay, one step ahead at 100 Hz) | picks P without flying AUTOTUNE | roll time constant 0.37-0.39 s and delay 20 ms, but FF 0.689 (log 48) and 1.729 (log 45) against 0.30-0.36 from every other estimate; pitch time constant 0.65-1.09 s | degenerate: the one-step coefficient is 0.97-0.99, so the gain is noise over a small lever. Discarded, and no P is proposed from it |
| `SERVO_AUTO_TRIM` alone | built in, and moves the I term into the trims | it moves a trim only within 40-60% of the range | the right elevon needs 32% |

### 2026-12-06, later: the roll trim is in the airframe

On the bench, at the proposed trims, Andy saw:

- the left elevon at 1390 us in line with the wing;
- the right elevon at 1330 us markedly trailing edge up;
- the right at 1572 us looking like the left at 1390.

The servo outputs against the commands (`AETR` against `RCOU`, logs 45
and 48) give the directions:

| | aileron +1000 cd (roll right) | elevator +1000 cd (pitch up) |
|---|---|---|
| left, C3 | -55 to -59 us | +53 to +56 us |
| right, C5 (reversed) | -56 to -57 us | -56 us |

So higher PWM is trailing edge up on the left and trailing edge down on
the right. In level flight the wing flew with the left elevon about in
line and the right well up: a right-roll trim, as the launches' roll to
the left implies.

That asymmetry is large, so the three things that could inflate it were
tested.

- **Motor torque: no** (`ft_torquecheck.py`). The torque point above
  rested on 3 s at zero throttle, too short for the integrator to
  unwind. Log 48's six glides under 5% throttle, 6.5-15.8 s long, kept
  roll I at +22 to +25 deg from start to end. By throttle band, log 48
  reads +24.2 deg at 0-5%, +24.0 deg at 5-30% and +23.6 deg at 30-60%;
  log 45 is as flat. Only log 44 (25 Hz) shows a slope, roll I falling
  0.15 deg per % of throttle, the wrong way for torque to be the
  trim.
- **A heavy wing half: no** (`ft_rollspeed.py`). A fixed moment would
  need about three times the trim at 13 m/s as at 23 m/s. Roll I in
  straight flight, by synthetic airspeed:

  | | 13-15 m/s | 15-17 | 17-19 | 19-21 | 21-25 |
  |---|---|---|---|---|---|
  | log 48 | +23.8 | +23.7 | +24.1 | +24.5 | +24.6 |

  Logs 44 and 45 read +22.5 to +25.2 deg across 9-25 m/s.
- **Blowback: at most a little.** It would need more trim when fast, and
  there is at most +0.8 deg across 13-25 m/s.

What is left is a roll moment that scales with dynamic pressure as the
elevons' own effect does. That is a geometric asymmetry:

- twist between the wing halves;
- toe on a winglet or fin;
- a warped elevon, or hinge lines that do not match, so that "in line"
  by eye is not the same aerodynamic zero on both sides.

That follows from the scaling and is not measured; the logs cannot
locate it.

The pitch trim behaves differently: it grows as the wing slows
(`ft_cgtrim.py`, 1,268 level samples):

- pitch I = +3.7 + 9.8 x (speed scaler)^2, R2 0.63;
- +13 to +21 deg at 10-14 m/s, against +9 to +10 deg at 16-20 m/s.

Lift coefficient rises as 1/V^2 in level flight, so this is up elevator
growing with lift coefficient: positive static margin. The CG is ahead
of the neutral point, not tail heavy. How far ahead cannot be told
without the surface angles; a dive test in MANUAL would.

### Superseded 2026-12-06, later: the proposal

The proposal above puts the trims straight at the level-flight positions.
With an asymmetry this large and its cause not found, do this instead:

1. Inspect the airframe and correct what is off:
   - sight along the trailing edge from behind for twist between the
     halves;
   - check the winglets for toe;
   - check how each elevon and its hinge sits.
2. If nothing is visibly off, trim halfway: `SERVO3_TRIM` 1425 and
   `SERVO5_TRIM` 1430. Then fly level FBWA with `SERVO_AUTO_TRIM` 1, which
   can take the right elevon to about 1406 us.
3. Judge by the next log. Roll I in level flight should sit near zero,
   and the wing should not roll off after a hand launch. If roll I stays
   large, trim was the wrong correction.

Also check the throws. If the elevons look matched at 1459 and 1532 us,
the right moving as far for 40 us as the left does for 69 us means
unequal throws, and every pitch command then rolls the wing a little.

The proposal is left in place because its numbers are the measured
level-flight positions, which is what the wing needed.

## Open

- Upstream: ArduPilot/ardupilot#35564 resets the fixed-wing shaper to the
  demand at rest after a bypass, as Copter's unshaped path does, with a
  SITL test of the same reset (`../35564/`); #35565 rate-limits "Bad
  launch AUTO" (`../35565/`). Neither has flown.
- Fly a script with `SCR_DEBUG_OPTS` 2 to show whether it runs from a
  flash image.
- #35410's rate-thread part, which needs OneShot motors.
- The elevon trim (section 4). First inspect the airframe for twist,
  winglet toe and elevon alignment, and match the elevon throws; then
  trim, and check roll I in the next log. After that, `AUTOTUNE` for P
  and D, at level 6 first.

## Tools

Added to `tools/`:

- `ft_planehealth.py` - Plane port health over windows: loop, load,
  memory, drops, ESC telemetry, elevon ranges, stacks.
- `ft_launch.py` - a launch at a fixed step: demanded and achieved
  attitude, the EKF and secondary AHRS, the pitch rate loop, elevons,
  motor, height, speed and peak acceleration.
- `ft_shapescan.py` - where Plane's pitch controller left its inverted
  branch, and how far the shaped target then went below the demand.
- `ft_launchsumm.py` - per log: launch triggers with their attitude, peak
  height, speed and acceleration.
- `ft_tail.py` - the last seconds of a log, for a log that stops.
- `ft_clock.py` - wall-clock span of a BIN (GPS time) and a tlog.
- `ft_logentry.py` - the card's log list from a tlog.
- `ft_tlogatt.py` - primary, secondary and accelerometer-only attitude
  from a tlog, with the script files a BIN logged.

Added 2026-12-06 for section 4:

- `ft_tuneparams.py` - the tune parameters each log flew, beside any
  `.param` files.
- `ft_ratetune.py` - `AP_AutoTune`'s FF estimate replayed over FBWA
  manoeuvres, a least-squares FF, the I terms in level flight, the
  output's terms, and the rate tracking.
- `ft_trimfit.py` - the elevon PWM in level flight, by throttle band;
  its plant fit was degenerate on these logs.
- `ft_launchtrim.py` - attitude and the I terms in the seconds after
  each launch.
- `ft_torquecheck.py` - roll I through glides and by throttle band, and
  its correlation with low-passed throttle.
- `ft_rollspeed.py` - roll I in straight flight by airspeed, with fits
  for a fixed moment and for blowback.
- `ft_cgtrim.py` - pitch I in level flight by airspeed, and its fit
  against the speed scaler squared.
