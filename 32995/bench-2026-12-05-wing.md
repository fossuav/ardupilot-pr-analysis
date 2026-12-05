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

## Open

- Upstream: ArduPilot/ardupilot#35564 resets the fixed-wing shaper to the
  demand at rest after a bypass, as Copter's unshaped path does, with a
  SITL test of the same reset (`../35564/`); #35565 rate-limits "Bad
  launch AUTO" (`../35565/`). Neither has flown.
- Whether the buzzer sounds with output 8 at function 0 in flight.
- Fly a script with `SCR_DEBUG_OPTS` 2 to show whether it runs from a
  flash image.
- #35410's rate-thread part, which needs OneShot motors.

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
