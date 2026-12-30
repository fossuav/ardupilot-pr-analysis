# PR 35358: Filter: calculate notch sine and cosine without libm

https://github.com/ArduPilot/ardupilot/pull/35358, opened 2026-11-23 from
andyp1per `pr-notch-sinf-cosf`, base upstream master `5ec9286ba1`. Two
commits: `53859c1138` (`CoefficientsTest`, passes on master) and
`bd5a581d84` (`calculate_sinf_cosf()` in `NotchFilter.cpp`). Head
`bd5a581d84`, unchanged since 2026-11-24.

**2026-12-30:** merged, approved, as `a1edd54372` (AP_Math) and `b2e75b81c5`
(Filter), with `44ff4bc37a` the notch coefficient test. As merged,
`sincosf_fast()` is off unless a board's hwdef defines
`AP_MATH_SINCOSF_FAST_ENABLED` 1, and no board does yet. #32995 is rebased
past it and has not turned it on.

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
  No reply to it, and head still `bd5a581d84`, at 2026-12-08 16:50 UTC.

## Plan, agreed with Andy 2026-12-08

Andy's position: other flight stacks do this, so there is precedent; a
4.2-point CPU saving on an H743 is large next to changes reviewed for
less; CMSIS is not a good alternative.

1. Move the function into AP_Math with its unit test, as tridge asked.
   Done 2026-12-08 on local branch `pr-notch-sinf-cosf-ap-math` (worktree
   `../ardupilot-sincos-h7`), not pushed: `53859c1138` (test, unchanged),
   then `03f85367eb` (AP_Math) and `3fd71e4842` (Filter).
   - API: `sincosf_fast(float, float *, float *)`, with sincosf()'s
     arguments at Andy's word so a platform's own sincosf() can replace
     it. Not named `sincosf` itself: on the host GCC merges every
     sinf/cosf pair into sincosf(), so a definition of that name would
     change all of SITL's trig.
   - Range: fast from 0 to pi. Other angles, infinities and NaN go to
     sinf()/cosf() through an out-of-line tail call, so the fast path
     keeps no stack frame. Inline, the fallback had cost a
     push/vpush/pop on every call.
   - Results are bit-identical to `bd5a581d84`'s helper on every float
     from FLT_MIN to pi (1,070,141,404).
   - Unit test: `test_sincosf_fast`, 2 s. It checks the documented bounds
     on every float from 1e-4 to pi and on 1 in 61 below that, and
     exact sinf()/cosf() results outside. It catches every constant
     mutation tried, including a zeroed Cody-Waite remainder.
   - Cost: 312 B of flash on TBS_LUCID_H7, MatekH743 and MatekF405
     (244 B before). 73 instructions against 67.
   - Not re-benched: the fast path is the same code plus the range check.
   - alpha2's RAMFUNC2 line has to become
     `libraries/AP_Math/sincosf_fast.cpp|sincosf_fast`.

   **Superseded the same day by the /pr-review round:** the branch was
   rebuilt as `pr-notch-sinf-cosf-ap-math-r3`:
   - `746844426c`: the test, with its tolerance reason corrected, `0.1f`
     and Q in failure messages.
   - `f5cdf05b18`: AP_Math. The function is now in `AP_Math.cpp`, as the
     external flash H7 linker scripts run `AP_Math.*` from ITCM and
     matched no `sincosf_fast.*`. The range check uses quiet comparisons
     (`isgreaterequal`/`islessequal`), so a quiet NaN no longer trips
     SITL's FE_INVALID trap. The test adds non-finite results, absolute
     bounds below 1e-4 from the smallest subnormal, `FastPathTaken`,
     scalar libm references through volatile pointers, and an FE_INVALID
     check.
   - The Filter commit on top, its comment cut to one line.

   Results:
   - Cost: 300 B of flash on TBS_LUCID_H7, MatekH743 and MatekF405
     (260 B function, 40 B fallback). The AP_Math commit alone leaves the
     TBS_LUCID_H7 image unchanged but for its git hash.
   - SPRacingH7: `sincosf_fast` in `.fastramfunc` (ITCM).
   - SPRacingH7RF (H730): its copter build already overflows ITCM by 168 B
     at the base, and 480 B with this. That overflow predates the PR.
   - The RP2350 RAMFUNC2 line has to be
     `libraries/AP_Math/AP_Math.cpp|sincosf_fast`.
   - The H7 was re-benched with the final code (below).

   **Superseded again the same evening by the H7 re-bench.** `r3` lost a
   third of the saving. The 2026-12-08 evening A/Bs on TBS_LUCID_H7 (48
   notches, CPU busy, idle-thread stats) show why:

   | Build | Function in | Range check | Busy | vs base |
   |---|---|---|---|---|
   | A, base | - | - | 83.87% | |
   | H, `bd5a581d84` helper | NotchFilter.cpp (O2) | no | 79.56% | -4.31 |
   | R | NotchFilter.cpp (O2) | quiet float compares | 79.90% | -3.97 |
   | Z | AP_Math.cpp (-Os) | no | 80.47% | -3.40 |
   | N, `r3` | AP_Math.cpp (-Os) | quiet float compares | 81.08% | -2.78 |

   Three boots each, from 15 alternating boots. `AP_Math.cpp` builds at
   the boards' -Os, which reorders the branches and does not schedule the
   FPU code for the M7; the callers are instruction-identical.

   Two fixes, then measured, two boots each in an 8-boot run:
   - **F:** AP_Math.cpp in a `push_options`/`optimize("O2")` region, with
     the range check as one unsigned compare of the bit pattern.
     A 83.85, H 79.72, F 79.86 (-3.99).
   - **I:** a `static inline` header like `div1000.h`. 80.01 (-3.84) and
     596 B of flash, as it inlines into the three template instances.

   Pushed 2026-12-09 to andyp1per `pr-notch-sinf-cosf` (forced, from
   `bd5a581d84`): PR head `11f38f81b8`, 3 commits. The title and
   description from `pr-description-draft.md` were posted the same
   morning (08:33Z), and the reply to tridge (`reply-draft.md`, as posted)
   went into his review thread:
   https://github.com/ArduPilot/ardupilot/pull/35358#discussion_r4853672336

   F is adopted. Final branch `pr-notch-sinf-cosf-ap-math` = `746844426c`,
   `0b2cc6d06d` (AP_Math, F), `11f38f81b8` (Filter, final message):
   - 328 B of flash on TBS_LUCID_H7, MatekH743 and MatekF405.
   - The H7 firmware equals the benched F build but for the hash, and
     the AP_Math commit alone leaves it unchanged but for the hash.
   - SPRacingH7: `sincosf_fast` in ITCM.
   - All unit tests and the four notch autotests pass.
   - A -0 angle now goes to libm, so the sine keeps its sign.
   - /pr-review verdict APPROVE at `11f38f81b8`, with a Codex audit of
     all 14 earlier findings: CLOSED.

   **2026-12-09: widened to -pi..pi and pushed again.**
   - Done at Andy's word ("otherwise it is only half a solution"). The
     function uses the angle's magnitude, the sine takes its sign through
     the sign bit, and the range check compares the magnitude's bit
     pattern. -0 now gives -0, as libm does.
   - Tests: each negative angle must give exactly the mirror of its
     magnitude's results, and the fast path must be taken in all six
     ranges. They catch a dropped sign and negatives sent to libm.
   - Cost: +24 B of function, 340-352 B in all on MatekF405, MatekH743
     and TBS_LUCID_H7. H7 notch: 80.09% against 80.00% busy for F, two
     boots each, inside the noise.
   - A Codex cold read raised the spill and sign masks on the notch's
     path (measured as above), the store order for aliased outputs and
     -0 under FE_DOWNWARD (both notes, left).
   - Folded into the AP_Math commit without a rebase and force-pushed:
     PR head `520049281d` (`746844426c`, `92a2112268`, `520049281d`).
     The description was updated for the range and the flash cost.

   **Other sinf/cosf callers, counted 2026-12-09.** A bench-only build
   linked with `--wrap` on sinf and cosf counted calls by return address
   into `@SYS/threads.txt`. One Stabilize boot each, armed, with the
   notch set:

   | Calls/s | H7 | F405 | RP2350 |
   |---|---|---|---|
   | AC_AttitudeControl::euler_derivative_to_body | 4,872 | 4,922 | 2,462 |
   | QuaternionT<float>::from_axis_angle | 1,598 | 3,404 | 2,613 |
   | body_to_euler_limit + body_to_euler_derivative | 3,248 | 3,282 | 1,642 |
   | AP_AHRS_DCM::update | 812 | 820 | 410 |
   | get_throttle_boosted | 406 | 410 | 205 |
   | EKFGSF_yaw::update (float there) | - | - | 1,025 |
   | Total | 11,055 | 12,981 | 8,499 |

   The RP2350's loop is 200 Hz, hence its lower attitude rates. Its PC
   samples put all of libm's sin/cos family at 0.5% of core0. Converting
   the pairs to sincosf_fast() would save roughly (estimated from per-pair
   costs, not measured):
   - F405: 0.6 points;
   - RP2350: 0.4 points of core0;
   - H7: 0.26 points (its EKF is double).

   The attitude controller and `from_axis_angle` are 80-90% of the calls.
   Not done: a follow-up PR, if wanted.

   **Hand-written assembler (tridge's question), RP2350, 2026-12-08:**
   the Pico SDK 2.1.1 M33 `sincosf` (`float_sci_m33_vfp.S`, `fsin_fcos`
   and `frrcore_v` sections, BSD-3), built into alpha2 as `.ramtext` and
   called from the notch with the angle's bits in r0. COM15, two boots
   each:

   | Build | Core 1 busy (PC samples) | Its own time |
   |---|---|---|
   | libm | 67.74% | 10.3% |
   | Helper | 60.81% | 2.5% |
   | Pico SDK assembler | 62.27% | 3.7% (code range 0x200010c0-0x200014ac) |

   It took 1.5 times as long per call as the C helper. Its accuracy was
   not measured, as no M33 emulator is installed and the sweep would have
   to run on the board.
2. Build it on `sincosf()`. On the H7 newlib's `sincosf()` is a real
   one-pass implementation (see "What the boards' libm is"), so the H7 may
   need no code of ours. Measured 2026-12-08 (next section): on the H7
   `sincosf()` saves 1.46 points against the helper's 4.25, a third of it,
   with no accuracy change. The rest needs our own code on the H7 too.
   The choice there is libm-exact at -1.46 or the helper at -4.25.
   Not decided.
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
  That build carried `bd5a581d84`'s helper patch-identical (#32995's
  README, the 2026-12-05 flights), so the flight evidence belongs to that
  commit. The planned rework (AP_Math, `sincosf()`, an RP2350 version)
  has not flown.
- Flight 2026-12-08, log 25, Loiter on alpha2 `abf668fd`, which carries
  `bd5a581d84` and `53859c1138` patch-identical, with the same notch
  setup: fundamental about 183 Hz down 26-31 dB, 250-400 Hz 28-36 dB,
  400-1000 Hz 39-42 dB, under 0.18 deg/s RMS above 80 Hz
  ([../32995/bench-2026-12-08.md](../32995/bench-2026-12-08.md) section
  7). A second flight of the same commit.
- Flights 2026-12-11, logs 29-32 (`STAT_BOOTCNT` 98, 99, 102, 103), on
  alpha3 `763b0cbc`, which carries `bd5a581d84` and `53859c1138`
  patch-identical as `2cbaac1aac` and `b49cda7f88`, with the harmonic
  notch on ESC telemetry (`INS_HNTCH_MODE` 3, `INS_HNTCH_OPTS` 22): Loiter
  and AutoAcro figures at up to 6.1 g. A third set of flights of that
  commit; the notch's attenuation was not measured on these logs. The
  PR's head since 2026-12-09, `520049281d`, has not flown.
- Flight 2026-12-22, log 52 (`STAT_BOOTCNT` 54, Raspberry Pi's R4 in the
  RP2350 quad), on `alpha3-auto-acro` `a86e4919d7`, which carries
  `bd5a581d84` patch-identical as `0e897f6d91` (its test commit
  `53859c1138` differs on this base, as `03d8dfea38`; not checked further),
  none of the head `520049281d`'s three commits, and the notch as before:
  Loiter and AutoAcro figures to 6.2 g. Attenuation not measured.
  `520049281d` has still not flown.

## Bench A/B on three boards, 2026-12-08: libm, `sincosf()` and the helper

Andy's proposal: call `sincosf()`, and write ArduPilot versions only
where newlib's is not a real one. Three builds per board, each on one
base, differing only in the notch's trig:
- A: libm `sinf()` and `cosf()`;
- S: A calling `sincosf()`;
- H: the helper.

Each board ran twelve boots, A S H H S A A S H H S A. Each was
force-armed with no motors, fed the injected ESC RPM sweep
(160-289 Hz), and held armed. Means of four boots (min-max):

| Board, notches, measure | A | S | H |
|---|---|---|---|
| TBS_LUCID_H7 (480 MHz), 48, rate thread 2 kHz; idle-thread busy | 84.03% (83.92-84.12) | 82.57% (82.45-82.65), -1.46 | 79.78% (79.65-79.85), -4.25 |
| RPI_UAVFC core1 (200 MHz), 48, rate loop 1.59 kHz; PC samples | 67.83% (67.55-68.09) | 68.25% (67.83-68.70), +0.42 | 60.80% (60.74-60.85), -7.03 |
| SpeedyBeeF405AIO (168 MHz), 24, 400 Hz loop; idle-thread busy | 80.73% (80.42-81.03) | 80.79% (80.53-80.92), +0.06 | 79.81% (79.70-79.90), -0.92 |

Builds:
- H7 and F405: A is `53859c1138` (the PR base with its test commit), S
  is A plus `sincosf()`, H is `bd5a581d84`.
- RP2350: H is alpha2 `7239862e92`. A reverts its helper and SRAM-line
  commits, and S puts newlib's `wf_sincos.o` in SRAM beside `sinf` and
  `cosf`.
- Each build was checked by disassembly to call only what it should.

Second measures:
- H7: `PM.Load` median 37.7 / 36.6 / 34.0%.
- RP2350:
  - `RPLD.C1` 65.71 / 66.19 / 57.72%;
  - trig share of core1 samples 10.03 / 11.61 / 2.54%;
  - worst armed rate-loop gap 0.92 / 0.93 / 0.87 ms.

What it shows:
- **H7.** `sincosf()` gives a third of the helper's saving (1.46 of
  4.25 points).
  - Accuracy does not change. On glibc 2.39, which is the same ARM
    optimized-routines code, `sincosf()` returns the same bits as
    `sinf()` and `cosf()` for all 125,262,021 floats from 1e-4 to pi
    (`tools/bench_sincos/sincosf_same.c`). This is a host proxy, not the
    board's own newlib binary.
  - The rest of the helper's saving is its single-precision polynomial,
    against optimized-routines' double-precision evaluation.
  - Flash: S is +640 B on A, because `sincosf` joins the `sinf` and
    `cosf` that other callers keep. H is +244 B.
- **RP2350.** `sincosf()` costs 0.42 points more than calling `sinf()` and
  `cosf()` directly, even with the wrapper in SRAM. The helper's 7.03
  points match 11-23's 7.3-7.6.
- **F405.** `sincosf()` changes nothing (+0.06, inside A's spread).
  - The helper saves 0.92 points at 9,600 recalculations a second.
  - The board's own setting (4 notches, fundamental only) recalculates a
    sixth as often, so about 0.15 points. That is scaled, not measured.
  - S is +44 B of flash and H +240 B.
- **The load measure.** The H7's idle-thread load reads within 0.65 points
  of section 17's J-Link PC sampling of the same notch code: 84.03 against
  84.63 with libm, and 79.78 against 80.43 with the helper. That was
  another session, on master `5ec9286ba1`.

Setup:
- **H7 and RP2350.** They ran the quad's set:
  - `INS_HNTCH_MODE` 3, `OPTS` 22, `HMNCS` 15;
  - static notches at 110 and 350 Hz;
  - `FSTRATE_ENABLE` 2, `FSTRATE_DIV` 2, `INS_GYRO_RATE` 2;
  - motors armed at zero output, bidirectional DShot off,
    `BRD_IDLE_STATS` 1.

  The H7 had no J-Link that day. Its load is the `ThreadsV3 LOAD=` line
  of `@SYS/threads.txt`: one read to reset, then four 30 s windows.
- **COM15.** It was a Simulation-on-Hardware board. It ran with its own
  values from 2026-12-07, in place of the simulator's:
  - `COMPASS_PRIO1_ID` 855305;
  - `GPS1_TYPE` 1;
  - `BATT_MONITOR` 4.

  Without them a forced arm fails ("EKF3 Roll/Pitch inconsistent").
- **F405.** It has no scripting and a 30-notch limit, and no rate thread,
  since this build keeps three IMU instances.
  - On this base, a triple notch on its 4 kHz gyro saturated the 400 Hz
    loop (`SYS_STATUS` load 1000) at 12 notches. So it ran
    `INS_GYRO_RATE` 1 with `OPTS` 22 and `HMNCS` 3: 24 notches, loop load
    52%.
  - Its three builds carry the same two bench-only additions: the Lua
    sweep in C++ in `Copter::rc_loop()`, and `--define
    AP_CPU_IDLE_STATS_ENABLED=1`.
  - It boots in Loiter, and its battery failsafe lands on USB power. The
    session switched to Stabilize and held `BATT_FS_*_ACT` at 0 while
    armed.

All three boards were restored:
- H7: master `e87d40e0`.
- COM15: the `2aa867de` Simulation-on-Hardware app, from its SWD
  readback. Identical up to the `LUIM` Lua image store, which the
  firmware rewrites.
- F405: 4.6.0-beta5 `1cfc2ea1`.

Their parameters match the morning's backups except those each board
rewrites itself (gyro offsets, calibration temperatures, baro ground
pressure, stats), and every script is back. Per-boot output, settings and
backups are in `data/bench-2026-12-08/`, and the tools are in
`tools/bench_sincos/`.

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
| Rely on newlib's `sincosf()` on the F4 and the RP2350 (Andy, 2026-12-08) | One call, no maths of ours | newlib's is a wrapper on those cores: RP2350 core1 +0.42 points, F405 +0.06, against the helper's -7.03 and -0.92 (bench, 2026-12-08). On the H7 it is real and saves 1.46 of 4.25, so the H7 is not settled by this row |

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
- `tools/bench_sincos/`: the 2026-12-08 bench A/B.
  - Builds: `build_all.sh` (H7 and RP2350) and `build_f4.sh` (F405, with
    the bench-only RPM source and idle statistics). They build in
    worktrees `../ardupilot-sincos-h7` and `../ardupilot-sincos-rp`.
  - Runs: `run_seq.py` / `run_seq_f4.py` drive the boots, and
    `bench_session.py` / `bench_session_f4.py` (Windows Python) handle
    setup, run and restore, parking and unparking the card's scripts.
  - Analysis: `rp_analyse.py` (PC samples, RPLD) and `load_analyse.py`
    (idle-thread windows, PM).
  - `sincosf_same.c` is the glibc bit-identity check.
- `data/bench-2026-12-08/`: local only, not committed, as this repo is
  public and `data/` is for SITL logs. It holds per-board results, each
  boot's `loads.json` and `threads` reads, the boards' parameters before
  and after, and the COM15 app readback as an apj. The results that
  matter are in the tables above.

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
