# PR 35358: Filter: calculate notch sine and cosine without libm

https://github.com/ArduPilot/ardupilot/pull/35358, opened 2026-11-23 from
andyp1per `pr-notch-sinf-cosf`, base upstream master `5ec9286ba1`. Two
commits: `53859c1138` (`CoefficientsTest`, passes on master) and
`bd5a581d84` (`calculate_sinf_cosf()` in `NotchFilter.cpp`). Head
`bd5a581d84`, unchanged since 2026-11-24.

**Read "Measured and rejected" before changing the code.** Every
alternative the 2026-12-08 dev call raised is there with its number.

## State, 2026-12-08

- tridge: CHANGES_REQUESTED. Wants it in AP_Math with a unit test, named
  `calculate_sinf_cosf_fast()`, and asks about MCU-specific versions,
  perhaps in assembler; asks whether the RP2350 has low-level trig, and
  whether updating the notches every 2nd or 3rd sample would do.
- IamPete1: STM32 CORDIC or CMSIS-DSP (`arm_sin_cos_f32`), behind a
  HAL-level fast trig function; the Filter library is an odd place for it.
- rmackay9, after the 2026-12-08 dev call: lukewarm. Concerns were the
  added complexity, and reduced accuracy on all boards to help one board.
  Alternatives raised: fewer notches (is 48 needed?), updating every other
  loop, an assembler version without the loss of accuracy, more low-pass
  filtering instead of relying on notches.
- lthall: could not justify the long-term support.
- AP-Review: ACCEPT at `bd5a581d84` (2026-11-24).
- Reply posted 2026-12-08:
  https://github.com/ArduPilot/ardupilot/pull/35358#issuecomment-7516661389,
  text as posted in [comment-2026-12-08.md](comment-2026-12-08.md). It
  answers the alternatives with the table below and states the plan.

## Plan, agreed with Andy 2026-12-08

Andy's position: other flight stacks do this, so there is precedent; a
4.2-point CPU saving on an H743 is large next to changes reviewed for
less; CMSIS is not a good alternative.

1. Move the function into AP_Math with its unit test, as tridge asked.
2. Build it on `sincosf()`. On the H7 newlib's `sincosf()` is a real
   one-pass implementation (see "What the boards' libm is"), so the H7 may
   need no code of ours. **Owed: an H7 bench A/B of newlib's `sincosf()`
   against the helper**, same setup as
   [../32995/bench-2026-11-23.md](../32995/bench-2026-11-23.md) section 17.
3. An optimised version for the RP2350. Candidates: this helper, or the
   Pico SDK's `sincosf` from `float_sci_m33_vfp.S` (BSD-3-Clause, so it can
   come into a GPLv3 tree). The Pico SDK's accuracy is undocumented and
   M33 code cannot run on the host, so it needs an accuracy test and a
   bench run on the RP2350.
4. The F4 and the F7s built single precision (F745, F732) have no real
   `sincosf` in newlib either (it calls `sinf` then `cosf`), so the helper
   would be their optimised version too.

Open: whether to widen the input range from 0..pi to -pi..pi so other
callers can use it (a sign fold, a few instructions, derived from the
source, not measured). Converting other callers belongs in its own PR.

## Where the hardware evidence is

All in the #32995 record, not repeated here:

- Found: RP2350 quad, 48 notches (4 motors, 4 harmonics, triple notch)
  re-centred at half the 3201 Hz gyro rate (`INS_HNTCH_OPTS` 22). `sinf`,
  `cosf` and helpers were 12.32% of core1's busy samples in log 15
  ([../32995/README.md](../32995/README.md), the 2026-11-23 entries and
  the table under "Where the time goes").
- RP2350 bench A/B: core1 67.3% -> 59.8% (three boots each); 67.2% ->
  59.6% over eight boots on the earlier inlined version; moving only
  libm's range reduction to SRAM gave 64.8% from 67.0%
  ([../32995/bench-2026-11-23.md](../32995/bench-2026-11-23.md) sections
  14 and 16).
- STM32H743 (TBS_LUCID_H7, 480 MHz) bench A/B, master `5ec9286ba1`
  against `3709950bca`, four boots each: CPU busy 84.63% -> 80.43%,
  `sinf`/`cosf` 6.43% -> helper 1.86%, worst armed rate-loop period 0.86
  -> 0.90 ms (section 17 of the same file).
- Flight 2026-12-05, log 18, Acro and Loiter with the notches at loop
  rate: fundamental (175-219 Hz) down 29-32 dB, bands above 22-45 dB,
  under 0.17 deg/s RMS above 80 Hz
  ([../32995/bench-2026-12-05.md](../32995/bench-2026-12-05.md) section 2).

## What the boards' libm is (derived from the source and the toolchain)

Inspection on 2026-12-08 of gcc-arm-none-eabi 10-2020-q4-major, not
measured on a board.

- Every ChibiOS board links the toolchain's newlib `libm.a`, with or
  without picolibc: `Tools/ardupilotwaf/picolibc.py` lines 472-477 keep
  it as `NEWLIB_LIBM`, and picolibc's own `libm/` directories are include
  paths only. **This corrects the #32995 record**, which called the H7's
  `sinf`/`cosf` "picolibc's table-driven versions, 524 and 444 bytes":
  those are the sizes of newlib's `lib_a-sinf.o` and `lib_a-cosf.o` in
  the `thumb/v7e-m+dp/hard` multilib. A note is added under section 17
  of `../32995/bench-2026-11-23.md`.
- By multilib, from `nm` and `objdump` of `libm.a`:

| Multilib (cores) | `sinf`/`cosf` | `sincosf` |
|---|---|---|
| `v7e-m+dp/hard` (H7, F767, F777: `-mfpu=fpv5-d16`) | ARM optimized-routines, double precision inside (`__sincosf_table`, `__inv_pio4`); `sinf` 148 instructions, 46 of them f64 | real, one reduction for both: 180 instructions, 51 f64 |
| `v7e-m+fp/hard` (F4; F745 and F732, built as `cortex-m4`/`fpv4-sp-d16`) | fdlibm: each runs `__ieee754_rem_pio2f` (185 instructions) above pi/4, then `__kernel_sinf`/`__kernel_cosf` | `wf_sincos.o`: calls `sinf` then `cosf`, 13 instructions |
| `v8-m.main+fp/hard` (RP2350 M33) | fdlibm, as above | wrapper, as above |

- glibc's `sinf`/`cosf`/`sincosf` (2.28 on) are the same ARM
  optimized-routines code (from glibc 2.28's release notes, not re-read),
  so the PR's comparisons against host glibc are comparisons against the
  H7's libm. Only fdlibm (F4, M33) was never compared.
- The helper is 67 instructions, 244 bytes, all single precision, on M4,
  M7 and M33 (`-O2 -fsingle-precision-constant`).
- GCC merges `sinf(x)` and `cosf(x)` into one `sincosf` call on the host
  (glibc) but not for arm-none-eabi, with or without `-fno-math-errno`:
  it does not know newlib has `sincosf`. Checked by compiling a two-line
  function both ways.
- The RP2350 port (`rp2350-v5-perf`) uses newlib's libm like the STM32s;
  it does not use the Pico SDK's float library.

## Alternatives compared on the host, 2026-12-08

`tools/sincos_compare/`, helper at `bd5a581d84`, host g++ with
`-ffp-contract=off`, glibc 2.39. Every float from 1e-4 to 0.96 pi (the
harmonic notch caps its centre at 0.48 of the rate). Notch depth is the
worst gain at the exact design centre over centres from 20 Hz to 0.45 of
the sample rate, coefficients calculated in float as `NotchFilter::init`
does and evaluated in double.

| | sin rel. error | cos abs. error | 40 dB, BW centre/2, 8 kHz | 60 dB, BW centre/4, 4 kHz |
|---|---|---|---|---|
| glibc `sinf`/`cosf` (= newlib on H7) | 6.3e-8 | 3.3e-8 | -40.0 | -59.4 |
| #35358 helper | 1.1e-7 | 7.8e-8 | -40.0 | -59.4 |
| CMSIS `arm_sin_cos_f32` | 2.5e-6 | 2.7e-7 | -40.0 | -58.6 |
| CMSIS `arm_sin_f32`/`arm_cos_f32` | 2.5e-5 | 1.9e-5 | -13.5 | -17.1 |
| Betaflight `sincosf_approx` | 6.0e-6 | 8.6e-7 | -40.0 | -59.4 |
| INAV `sin_approx` (order 9) | 7.5e-7 | 1.8e-7 | -39.9 | -58.6 |
| Betaflight before #14790 (order 7, `VERY_FAST_MATH` as reported for parent `a6bfae2a9d`, not re-checked) | 1.7e-6 | 1.1e-6 | -39.3 | -53.7 |
| ST's CORDIC bound as an offset | - | 2.0e-6 | -31.0 | -36.7 |

The last row is not a CORDIC: it is the exact value pushed by ST's
stated worst residual (1.9e-6), so it is pessimistic. The full output,
including the 1, 2 and 4 kHz columns and the centre error in Hz, is
`tools/sincos_compare/results-2026-12-08.txt`.

## Measured and rejected

Rows are added, never pruned. Each keeps its argument.

| Change | Argument for it | What settled it |
|---|---|---|
| CMSIS `arm_sin_f32`/`arm_cos_f32` | Already vendored with GyroFFT; a table lookup | Linear interpolation on 512 points: a default 40 dB notch only reaches -23.7 dB at 4 kHz and -13.5 dB at 8 kHz (host, 2026-12-08) |
| CMSIS `arm_sin_cos_f32` (IamPete1) | Already vendored; computes both together | Accurate enough (above), but takes degrees, reads a 2052-byte table plus 292 bytes of code, is vendored for M3/M4/M7 only and linked only for cortex-m4/m7 (`chibios.py` line 800), so not the RP2350. ST's AN5325 Rev 9 Table 2 (G474) puts it at 405 cycles against 416 for `sinf` + `cosf`. Not measured on our boards |
| STM32 CORDIC (IamPete1) | 29 cycles integer, 79 with float conversion (AN5325 Table 2) | Not on the H743, H750, F4, F7 or RP2350 (AN5325 Table 1; ChibiOS device headers define `CORDIC_BASE` for G4, H56x/H573, H72x/H73x, U5 only). ST quotes 19 bits, 1.9e-6; at that bound a 60 dB notch at 4 kHz is -36.7 dB |
| Drop the Cody-Waite low terms | `omega` is itself built from float pi, and b1 comes out 6% closer to the exact design in RMS | Coefficient sets differing from glibc go from 8.1% to 21.8% (log-spaced centres); kept (PR description) |
| Move only libm's range reduction to SRAM on the RP2350 | No new maths to maintain | 67.0% -> 64.8%, about a third of the helper's saving (../32995/bench-2026-11-23.md section 16) |

Raised in review and not measured, so not rejected: fewer notches,
updating every 2nd or 3rd sample, more low-pass filtering (rmackay9,
tridge). Halving the update rate would halve the cost by construction,
but changes the notch's tracking, so it is a behaviour change needing a
flight; fewer notches and more filtering are a tuning choice the user
makes, not a replacement for a cheaper update. Assembler (rmackay9): the
Pico SDK's M33 `sincosf` is the existing candidate, plan item 3.

## Precedents

Other projects, from pinned sources read on 2026-12-08. Thread dates and
reasons are as reported in the PR threads, not re-read.

- Betaflight master `cd60c52c83`: `sincosf_approx()` (`maths.c`), one
  single-precision reduction (no Cody-Waite) and short polynomials for
  both values. `filter.c` calls it at lines 182, 221 and 261, the last two
  `svfNotchUpdate` and `rpmNotchUpdate`, so every dynamic and RPM notch
  update. Added by betaflight/betaflight#14790 (merged 2026-03-04, "faster
  cos and sin method"); its author declined CMSIS over the 512-entry
  table. betaflight/betaflight#15056 (2026-05-31) moved the notches to
  state-variable filters, "CPU load is down about 1% on an f411".
  Betaflight's unit test allows 3.2e-6 (sin) and 3.5e-6 (cos) absolute.
  No angle identities for harmonics in any version checked.
- INAV `c032abc836`: `biquadFilterInit` calls `sin_approx`/`cos_approx`
  (order 9 polynomial, `filter.c` line 216); the RPM filter updates every
  motor, axis and harmonic at 500 Hz. INAV also has an RP2350 port.
- PX4 `ae393819f8`: libm. `NotchFilter::setParameters` needs only `cosf`
  when only the centre moves, because its bandwidth is in Hz; ArduPilot's
  constant-Q notch needs the sine too.
- CMSIS-DSP: above. Its group documentation for SinCos (360 values,
  linear, "5 digits") does not match the code (512 values, cubic Hermite).
- Pico SDK 2.3.1: on RP2350 `pico_float` wraps `sinf`, `cosf` and
  `sincosf` with `float_sci_m33_vfp.S` (a two-part pi/2 reduction, a
  33-entry angle table, short polynomials, `sincosf` sharing the
  reduction). No published accuracy or cycle figures.
- RP2350: no trig hardware. Its bootrom source has no float library,
  unlike the RP2040's (`mufplib.S`, CORDIC `fsin`/`fcos`/`fsincos`); no
  datasheet sentence found saying so outright.

In tree:

- `uint64_div1000()` (`libraries/AP_Math/div1000.h`, tridge, `49c3536ca7`
  2023-12-20): "faster than the normal gcc implementation using by about
  3x", with exhaustive checks in `AP_Math/tests/test_math.cpp`. The shape
  tridge asked for.
- `Quaternion::from_axis_angle_fast()` and `rotate_fast()`
  (`quaternion.cpp`, since `1f7e393e38`, 2014): Taylor-series sine and
  cosine for small angles; Plane's ACRO uses `rotate_fast`.
- `common_extf.ld` (external-flash H7s) puts `*libm.a`, AP_Math and the
  filters in ITCM or RAM, "a selection of performance critical functions
  driven by CPUInfo results".

## Other call sites in the tree (derived from the source, not measured)

They justify AP_Math as the home but are far colder than the notch.

- `AC_AttitudeControl::body_to_euler_limit` (line 1275),
  `euler_derivative_to_body` (1345), `body_to_euler_derivative` (1365):
  sine and cosine of roll and pitch each.
  `input_euler_angle_roll_pitch_euler_rate_yaw_rad` with rate
  feed-forward calls the first twice, the second twice and the third
  once, and `attitude_controller_run_quat` adds about four
  `from_axis_angle`: about 14 pairs per pass, 5.6k pairs/s at 400 Hz.
- `Quaternion::from_euler` (3 pairs), `from_axis_angle` (1),
  `Matrix3::from_euler` and `from_euler312` (3 each), `Vector2/3::rotate`.
- `AC_PosControl::lean_angles_rad_to_accel_NED_mss` (3 pairs).
- EKF-GSF (`EKFGSF_yaw.cpp` 339, 365) uses `ftype`, double on the H7, so
  a float helper does not apply there.
- `LowPassFilter2p::compute_params` recomputes only when the cutoff
  changes.

The notch on the RP2350 quad runs 48 pairs per update at 1600 Hz, about
77k pairs/s, against about 5.6k for an AltHold attitude pass. Scaled from
the H7's 6.43%, the attitude controller's share would be about half a
point; an estimate, not measured.

## Files

- `comment-2026-12-08.md`: the PR comment as posted.
- `tools/sincos_compare/compare.cpp`: the harness. `helper.inc` is the
  function at `bd5a581d84`; `others.inc` hand transcriptions of CMSIS,
  Betaflight and INAV with their sources and licences; `cmsis_table.inc`
  CMSIS's sine table as data; `results-2026-12-08.txt` the output.

## Reproduce

```
cd 35358/tools/sincos_compare
g++ -O2 -ffp-contract=off -o /tmp/compare compare.cpp && /tmp/compare
```

The output should match `results-2026-12-08.txt`. To re-take the helper
from a later head:

```
git -C <ardupilot> show <head>:libraries/Filter/NotchFilter.cpp \
  | sed -n '/^static void calculate_sinf_cosf/,/^}/p' > helper.inc
```

The libm table: `arm-none-eabi-nm` and `arm-none-eabi-objdump -d` on
`$(arm-none-eabi-gcc <cpu flags> -print-file-name=libm.a)` for each
multilib, looking for `__sincosf_table` against `__ieee754_rem_pio2f`.
