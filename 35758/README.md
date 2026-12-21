# PR #35758 - warn of an accelerometer that keeps clipping (AP_InertialSensor)

[ArduPilot/ardupilot#35758](https://github.com/ArduPilot/ardupilot/pull/35758),
opened 2026-12-19 at `b1dd846409` (andyp1per:pr-ins-clip-warning, four
commits on master `56da91897e`) after a full self-review. Not flown.
*2026-12-20*: head `c8327b824e`, the check that spans arming skipped;
AP-Review ACCEPT there. See "2026-12-20: AP-Review".

Sends `IMU1 accel clipping, check vibration` (critical) when an
accelerometer in use clips on more than 1% of its samples in 4 one second
checks in a row while armed, at most every 30 s. On by default, no
parameter, +272 bytes on MatekH743, not built at 1 MB of flash or less.

## Where the limits come from (tier 1, offline)

The rule was run offline in Python over 1058 logs: 1412 armed periods, 35.2
hours, 100 of them scripted aerobatics. The C++ has not been replayed. The
ranges come from moving the 1 Hz checks in 0.1 s steps.

| Limit | Armed periods warned | Aerobatic |
|---|---|---|
| 0.5%, 4 checks | 19 to 26 | 1 to 6 |
| 1%, 3 checks | 20 to 28 | 1 to 6 |
| 1%, 4 checks (the PR) | 17 to 20 | 0 to 1 |
| 1%, 5 checks | 15 to 16 | 0 |
| 2%, 4 checks | 12 to 15 | 0 |

- 25 to 29 messages in all, at most 5 in one armed period. None on the
  ground, on landing, or in the 6 detected crashes (2 of which clipped).
- In 8 of the 20 periods warned at any phase the first warning came within
  6 s of take-off.
- The real cadence of `one_Hz_update()`, from the spacing of UART messages:
  55,274 intervals in 213 logs, p1 0.999 s, p99 1.015 s, p99.9 1.038 s. So
  clips are not divided by the elapsed time.

## Corrected during the review

- Three checks, not four, were first called "3 seconds in a row". A burst
  of 1.05 s can touch three checks. With four, 2 s or less never warns and
  5 s always does; hard clipping warns after 3 s.
- The autotest's 1 s knock lasted 1.8 s and passed by 50 ms. It is now
  1.2 s in every run, against 2 s.
- "23 of 1234 flights" used the wrong rate for the first two Invensense
  drivers: the rate is `IMU.AHz` over an oversampling set by
  `INS_GYRO_RATE`, not always a quarter. It also ignored the phase of the
  checks and armed time on the ground.
- "0.1 m/s of extra vertical velocity innovation at 1 to 5% clipped" came
  from the same wrong rates. Corrected, paired between lanes: +0.11 m/s,
  90% interval -0.04 to +0.54, 10 logs. No effect is shown, so the PR
  claims none.

## Refuted, and will be raised again

- "The 1 Hz task can run late": measured above, under 4% in 99.9%.
- "Reading the clip count is a data race": one aligned 32-bit read, as the
  VIBRATION message and VIBE already do.
- "Clips from before arming count": one check of four at most.

## Known limits (derived from the source unless marked)

- Fast sampling on the first two Invensense drivers counts a clip per FIFO
  read, and again if the filtered sample is over. 14 to 16 of the warned
  periods are theirs; 12 to 14 with the counts halved (measured).
- The BMI088 counts from 15.5 g on a 24 g range. 0 of 227 logged BMI088
  periods warned (measured). Corrected in #35759.
- SCHA63T full scale is 6.7 g, so it never warns.
- Clips are tested after rotation, so a 45 degree mount can hide them.
- Not a predictor of Copter's vibration failsafe: 10 of those had clipping
  in the 5 s before, all in bursts too short to warn (measured).
- The test cannot tell three checks from four; 7 other broken versions of
  the rule fail it.

## Reproduce

`tools/`: `scan.c` and `scan2.c` pull VIBE, EV, ERR, ARM, MSG and IMU.AHz
from each log listed in `logs.txt`; `gr.c` reads `INS_GYRO_RATE`; `an.py`
finds the flights, `arm.py` and `arm5.py` score the rule over armed
periods, `old4.py` halves the older Invensense counts, `uart.c` measures
the 1 Hz cadence, `knock.py` times the test's clipping from its own log.
The logs are real flights and are not here.

Test: `Tools/autotest/autotest.py test.Copter.AccelClippingWarning`

## 2026-12-20: AP-Review

- Round 1, COMMENT at `b1dd846409`. Two low should-fix items: clips
  counted just before arming could make the first armed check qualify,
  and a late 1 Hz check compares a longer interval's clips with one
  second of samples. The first is fixed in `c8327b824e`: the check that
  spans an arming change is skipped, and the autotest covers it (the new
  subtest fails on the previous head). The second is left as it is: 99.9%
  of the checks came within 4% of a second over 213 logs (above), so the
  limit stays above 0.96%, and even 0.5% only takes the armed periods
  warned from 17-20 to 19-26 of 1412. Answered in the thread 2026-12-20.
- Round 2, ACCEPT at `c8327b824e`. Minor, optional: a disarm and re-arm
  both between two checks keep the armed streak, which can bring a true
  warning forward by up to a second; the late-check and `millis()` wrap
  points need no change. A data race on the clip counter was raised and
  dismissed both times (one word-sized writer).

## On the SFD beta

Carried from topup15 (2026-12-19), at `c8327b824e` from topup16. No
flight on the beta has clipped long enough to warn, so the warning has no
flight evidence yet.
