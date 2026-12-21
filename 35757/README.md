# AP_InertialSensor: check each gyro's raw noise once, and fly on a clearly quieter one

**Open, draft, as [#35757](https://github.com/ArduPilot/ardupilot/pull/35757)**,
opened 2026-12-19 from `andyp1per/ins-gyro-noise-check`. Head
`dcebe045fa` (2026-12-21). Record written 2026-12-21, after four review
rounds; the heads before are in "Review history".

Stacks on #35366's six commits as they apply to master (`06d2aa620c` to
`983f80156a`); the last eleven are this PR's:

| commit | subject |
|---|---|
| `1e27007e34` | AP_InertialSensor: return the asked-for gyro's raw rate (#35262's one-line fix) |
| `59e5175071` | AP_NavEKF3: say which IMUs have a healthy core and save EK3_PRIMARY |
| `8770473afe` | AP_InertialSensor: give each IMU the raw gyro noise expected at rest |
| `83b5f02455` | SITL: add a gyro noise floor for chosen gyros |
| `c066d83f32` | AP_InertialSensor: add SITL's gyro noise floor |
| `db53533055` | AP_InertialSensor: check each gyro's raw noise once with INS_GYR_CAL 2 or 3 |
| `8a21863ff4` | AP_AHRS: recommend or fly on the gyro the noise check finds clearly quieter |
| `613a994797` | Tools: add the gyro noise check build option |
| `6d85dbf3c8` | SITL: add a USB connection |
| `759faadf57` | AP_HAL_SITL: report the simulated USB connection |
| `dcebe045fa` | autotest: check INS_GYR_CAL 2 and 3's gyro noise check |

## Status (one line)

AP-Review REQUEST CHANGES at `dcebe045fa` (2026-12-21), two blockers not
yet answered. Bench-tested on one board; choosing a gyro with
`INS_GYR_CAL` 3 has not run on hardware. On the SFD beta since topup12,
at `dcebe045fa` from topup19.

## What it does

`INS_GYR_CAL` 2 runs the start-up gyro calibration and, once, measures
every gyro's raw noise at rest, powered up on a battery and held still:
ten one-second chunks of samples from before the filters, the median RMS
of each gyro. It warns of a gyro above 7 times its part's expected noise
and recommends one more than 10% quieter than the one in use. 3 does the
same and flies on that gyro, making its EKF3 core the primary and saving
`EK3_PRIMARY`. Both then set `INS_GYR_CAL` back to 1. Built only where a
board's hwdef sets `AP_INERTIALSENSOR_GYRO_NOISE_CHECK_ENABLED`, and in
SITL; it needs EKF3.

A gyro's expected noise is its datasheet's rate noise density times the
root of the bandwidth its driver sets (or of Nyquist where the datasheet
gives none, or the datasheet's RMS figure where it gives one). Gyros are
compared by noise density, RMS over the root of that bandwidth, so parts
and rates compare fairly.

## Evidence

- Bench (tier 1), 2026-12-20, a TBS Lucid H7 v1 on its 6S pack: 0.20
  deg/s RMS raw at rest on USB, 1.85 on the pack, 20 times what its
  ICM-42688 should give. Started with the pack connected it warns of both
  gyros at 1.91 and 1.97 deg/s, 22 times expected, and again after a
  reboot. Started on USB with the pack connected after, its gyros read
  0.25 and 0.18, 2.8 and 2.0 times, which is why the check now asks to be
  powered up on battery: a pack connected late leaves the gyros quiet
  until the next boot. Why is not known.
- Logs (tier 1, offline): raw gyro logs from 67 boards, about 1,090
  IMU-logs, of eleven Invensense and Bosch parts. Healthy gyros read 0.4
  to 2.7 times their part's expected noise, faulty ones 5.6 to 160 times,
  so 7 leaves a factor of about 2.7 either side. The 10% margin is twice
  a board's boot-to-boot spread of 2-5%.
- SITL (tier 2): `Copter.GyroNoiseCheck`, EKF3 cores on IMU0 and IMU2 of
  three, `SIM_GYR_FLR` making IMU0 noisy, `SIM_USB_CONN` and the battery
  for the power order; `Plane.GyroNoiseCheckBeforeGPS` has the check
  finish before EKF3 starts. The PR says each fails with its condition
  broken; AP-Review's round 4 disputes one leg (below).
- Flash, Copter, against #35366: +120 bytes MatekH743 and +72 MatekF405
  as built by default (the accessor fix and the core lookup); +4028 on
  MatekH743 with the check on, about 400 of them its messages.

## The ST parts (tier 3, datasheets only)

None of the logs was of an ST part, and SITL has none, so these rest on
the datasheets alone. Densities in deg/s/sqrt(Hz):

| part | density | document |
|---|---|---|
| LSM6DSV16X (and LSM6DSV, same WHO_AM_I) | 0.0028 | DS13510, DS13476 |
| LSM6DSV32X | 0.0028 | DS13511 |
| LSM6DSK320X | 0.0038 | DS15060 |
| ASM330LHH | 0.005, at its 1137 Hz cutoff at 3333 Hz | DocID031239 |

The LSM6DSV bandwidth at the PR head is the LPF2 table's cutoff with LPF1
off: 342, 491, 528 and 537 Hz at 1, 2, 4 and 8 kHz. The driver's HAODR
mode 1 rates are 4% above the 960 Hz family the tables list, and each
takes the nearest listed rate.

#35774 turns the LSM6DSV gyro's LPF1 on at 1 kHz with LPF1_G_BW 001.
The LPF1 + LPF2 table gives 195 Hz at 960 Hz for that setting in all four
datasheets (DS13476 table 63, DS13510 table 64, DS13511, DS15060). With
both PRs merged and 342 Hz left in, the check expects sqrt(342/195) =
1.32 times the noise an LSM6DSV makes at 1 kHz, and reads its density as
1.32 times too low against another gyro. Whichever lands second makes
`gyro_noise_bandwidth_hz()` return 195 Hz at 1 kHz; the PR description
says so. The SFD beta carries both and has the fix (`d4128afca8`, beta
only).

## Review history

AP-Review, every round REQUEST CHANGES:

| round | head | date |
|---|---|---|
| 1 | `89b34b1cbb` | 2026-12-19 |
| 2 | `1330a99996` | 2026-12-19, after the round 1 answer |
| 3 | `6afd608e34` | 2026-12-20 |
| 4 | `dcebe045fa` | 2026-12-21, after the round 3 answer at that head |

Fixed by round 4: the low-battery USB reading, the fallback-gyro refusal
(which went into #35366 as `afbadbba73`), the pending `EK3_GSF_RUN_MASK`
comparison and leaving out a gyro the check warned of.

Round 4's blockers, not yet answered:

1. Option 188 (#35366) can still move the primary to a gyro at another
   raw rate while the fast rate thread keeps the first gyro's dt. The
   answer so far is that this lands after #35262, which makes the rate
   thread follow the gyro; the bot asks to land after #35262 or refuse a
   mixed-rate gyro while the fast loop or raw FFT is in use. The noise
   check itself only moves to a gyro within 5% of the primary's rate.
2. The test leg "An EK3_GSF_RUN_MASK edit waiting for a reboot keeps
   EK3_PRIMARY too" failed in 7 of 7 of the bot's local runs, and fails
   the same way with the mask comparison removed: the check finishes and
   saves `EK3_PRIMARY` before `reboot_sitl()` returns, so the edit comes
   too late. Suggested: hold the check first (`SIM_BATT_VOLTAGE` 0.8,
   `SIM_USB_CONN` 0), make the edit, then set the battery to 12.6. On the
   SFD beta's topup19 `GyroNoiseCheck` passed; not yet reproduced either
   way at the PR head.

Minor, open: a monitor silent on USB with a pack connected within 3 s
still lets a USB-first start be measured; `usb_connected()` needs a host,
so a power-only cable reads as no USB; an option 188 position held from
boot is accepted before the cores start; the refusal checks the gyro but
not the accel.

## On the SFD beta

Carried from topup12 (2026-12-19). Built in on the SFD boards above
1 MB and in SITL, and left out on the others as the PR leaves it out;
it runs only with `INS_GYR_CAL` 2 or 3. At `6afd608e34` in
topup17, at `dcebe045fa` in topup19 (2026-12-21). On the bench
2026-12-20 as above. Not flown: no flight has run a choice with 3.

## Left as they are (from the PR)

- It relies on the vehicle being held still and level; a vehicle rocked
  so its mean rate averages to zero passes as still.
- Density compares broadband noise; a narrowband tone is not weighed.
- `INS_GYR_CAL` is saved back to 1 before `EK3_PRIMARY`, so a power cut
  between the two loses the choice.
- SITL does not exercise the healthy-core test, a warned gyro passed
  over, a stuck axis, or a compatible gyro chosen over a quieter
  incompatible one.

## Reproduce

```bash
# worktree at the PR head
./waf configure --board sitl && ./waf copter plane
Tools/autotest/autotest.py test.Copter.GyroNoiseCheck
Tools/autotest/autotest.py test.Plane.GyroNoiseCheckBeforeGPS
```

The bench board and the logs are real hardware and are not here.
