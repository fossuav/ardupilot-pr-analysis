Title: Filter: calculate notch sine and cosine with sincosf_fast()

### Summary

If you fly a multirotor with per-motor harmonic notches updated at loop rate, the autopilot recalculates every notch it moves, up to half the gyro rate in the rate thread, and each needs the sine and cosine of the same angle. With 48 notches on an STM32H743 that was 6.4% of the CPU. This adds `sincosf_fast()` to AP_Math, which calculates both from one angle reduction, and uses it in the notch. The H743 bench goes from 83.9% to 79.9% busy, and the notch coefficients are as close to the exact design as libm's.

### Classification & Testing (check all that apply and add your own)

- [x] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested manually, description below (e.g. SITL)
- [x] Tested on hardware

Motorless benches with injected motor RPM, CPU busy (the H743 and F405 from the idle thread's statistics, the RP2350's rate core from PC samples over SWD):

| Board, notches, update rate | libm `sinf()`/`cosf()` | this PR |
|---|---|---|
| TBS_LUCID_H7 (H743, 480 MHz), 48, 2 kHz rate thread, two boots each | 83.9% | 79.9% |
| SpeedyBeeF405AIO (F405), 24, 400 Hz loop, four boots each | 80.7% | 79.8% |
| RPI_UAVFC (RP2350, #32995) rate core, 48, 1.6 kHz rate thread, two boots each | 67.7% | 60.8% |

The F405 and RP2350 figures were measured with the same arithmetic as a static function in NotchFilter.cpp, bit-identical to `sincosf_fast()` on every float from FLT_MIN to pi.

Flown with the same arithmetic on an RP2350 quad in Acro and Loiter with the notches at loop rate: the motor fundamental (175-219 Hz) came down 29-32 dB and the bands above it 22-45 dB.

The AP_Math test checks the documented error bounds on every float from 1e-4 to pi, and the Filter test compares all five notch coefficients with an exact design. `StaticNotches`, `DynamicNotches`, `DynamicRpmNotches` and `DynamicRpmNotchesRateThread` pass in SITL. Costs 340 to 352 bytes of flash on MatekF405, MatekH743 and TBS_LUCID_H7.

### Description

As tridge asked, the function is in AP_Math with its own test. It takes `sincosf()`'s arguments, so that a platform with a faster `sincosf()` of its own can be put in its place later. Angles outside -pi to pi go to `sinf()` and `cosf()`.

It can also replace other sine and cosine pairs, which is left for a follow-up. Counted on the same benches, armed in Stabilize, other code calls `sinf()` and `cosf()` 8,500 to 13,000 times a second, nearly all for the sine and cosine of one angle:

| Calls a second | H743 | F405 | RP2350 |
|---|---|---|---|
| `AC_AttitudeControl::euler_derivative_to_body` | 4,872 | 4,922 | 2,462 |
| `Quaternion::from_axis_angle` | 1,598 | 3,404 | 2,613 |
| `AC_AttitudeControl::body_to_euler_limit` and `body_to_euler_derivative` | 3,248 | 3,282 | 1,642 |
| `AP_AHRS_DCM::update` | 812 | 820 | 410 |
| `EKFGSF_yaw::update` (float on the RP2350) | - | - | 1,025 |
| All callers | 11,055 | 12,981 | 8,499 |
| Estimated saving if converted, points of CPU | 0.26 | 0.6 | 0.4 (main core) |

The estimates use each board's measured cost per pair. The H743's EKF runs in double precision, so it is not among them.

It is on by default because the coefficients are as close to the exact design as libm's. Over 4 million random notches (400 Hz to 8 kHz, 5 Hz to 0.49 of the rate, Q 1-100) the largest error in each coefficient is the same as with glibc, and b1's RMS error is 1.03e-7 against 1.02e-7. Over every float angle from 1e-7 to pi, at Q 0.5, 11.7 and 100, the same coefficient sets are unstable with either. Putting it behind a define would be a small change if that is preferred.

#### Detail for reviewers, not needed to review the change in outline

- Sine and cosine are up to 1.5 ulp from exact, against 0.6 for glibc. The gain close to a notch's exact centre can still move. It moved under 0.2 dB in 200,000 random typical notches (1-8 kHz, centre from 30 Hz, 15-40 dB, Q 1-11.7). The most found is 1.1 dB, within 0.01 Hz of the centre of a 30 Hz, Q 11.7, 40 dB notch at 8 kHz. Very deep notches at a low frequency or high Q can differ by tens of dB in either direction there, because one ulp moves the centre; with glibc those notches are just as far from the design.
- A negative angle uses its magnitude, and the sine takes its sign; on the H743 notch bench this costs nothing measurable (80.09% against 80.00% busy). The range check is one unsigned comparison of the magnitude's bit pattern, which also sends infinities and NaN to libm and raises no floating point exception for SITL to trap. The function is built at O2 in a pragma region: at the -Os most boards use, the H743 bench ran 0.9 points slower with it.
- newlib's own `sincosf()` gives a third of the H7's saving (84.0% to 82.6% in an earlier run) and nothing on the F405 or RP2350, where it calls `sinf()` then `cosf()`.
- glibc's `sinf()` and `cosf()` are the code newlib has on the H7 (ARM's optimized-routines). newlib's older versions on the F4 and RP2350 were not compared.
- Updating the notches every 2nd or 3rd sample would cut this cost in proportion, but changes how closely the notches track the motors, which is a separate behaviour change. #34436 makes the rate thread honour the loop rate option; it does not replace this, as the quad above sets that option.
- CMSIS and CORDIC were compared in the comment above: not available on these MCUs, or too coarse for a notch. Hand-written assembler: the Pico SDK's M33 `sincosf()` (table and short polynomials, one shared reduction) took 1.5 times as long per call as this C on the RP2350 (3.7% of the rate core against 2.5%), as half the notch's angles are above 1 rad and need its reduction.
- Dropping the Cody-Waite low terms makes b1 6% closer to the exact design in RMS, because omega is itself built from float pi, but the coefficient sets that differ from glibc go from 8.1% to 21.8%, so they stay.
- Pre-existing, not changed here, found while testing this: a composite harmonic notch's outer sections can reach the last floats below Nyquist, where rounding puts a pole just outside the unit circle, with libm as well; and a fixed single notch ignores a bandwidth-only change, as `init_with_A_and_Q()` compares only centre, rate and A.
