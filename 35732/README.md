# PR #35732 - The gyro FFT follows the gyro's measured sample rate (AP_GyroFFT, AP_InertialSensor, AP_HAL, SITL)

Opened 2026-12-17 from `andyp1per:pr-fft-gyro-rate`, off master
`209b64a354`, at `4736df25dd` (six commits), after one full `/pr-review`.
The pre-squash branch is kept as `pre-squash/pr-fft-gyro-rate-20261217-1439`.

## Status (one line)

Open, not a draft; flown once (below). CI and the review bot not yet seen.

## Rebased onto #31157 (2026-12-17)

Peter's #31157 (FFT pre-arms: reject FFT_MINHZ at or above FFT_MAXHZ or
the Nyquist limit, and skip analysis while the configuration is
invalid) merged to master as `898241a9e0`, and conflicted with this
branch's `update_parameters()`. Rebased and force-pushed as `600d7f7006`
(leased on `4736df25dd`; the old head kept locally as
`pre-rebase/pr-fft-gyro-rate-20261217`):
- the rate-following block runs first, #31157's parameter read, validity
  check and clamp after it, so they see the measured rate;
- this branch's own guard (not taking a rate whose Nyquist cap falls
  below FFT_MINHZ) is gone: #31157 now marks such a configuration
  invalid and fails pre-arm, which says why, where the guard kept the
  old rate silently;
- #31157's `nyquist_limit_hz()` comment says "its sample rate", not
  "the configured" one.

Tests on the rebased tree: GyroFFTSampleRate (250.0 Hz on IMU1 at 1030
Hz and IMU2 at 783 Hz), Copter's six FFT tests, Plane FFTPrearms and
QuadPlane GyroFFT pass. Two runs failed first with "Did not detect
reboot": two SITLs run at once in one worktree share its eeprom.bin.
Run one at a time, both passed.

## What it does

- AP_GyroFFT took the gyro's sample rate once at boot, before the INS had
  measured it, and kept it. An IMU whose clock runs off nominal then has
  every frequency the FFT reports, and any notch it drives, scaled by
  that error. While disarmed, `update_parameters()` now takes the INS's
  measured rate of the gyro whose window the FFT reads (a new accessor,
  `get_raw_gyro_window_rate_hz()`: the FFT reads the primary's window,
  `get_raw_gyro_rate_hz()` returns the first usable gyro's), and moves
  the bin width and frame time with it.
- Not mid-frame (`_analysis_started`, set by the FFT thread under the
  semaphore before it reads the bin width), and not to a rate whose
  Nyquist cap would fall below FFT_MINHZ, which would reverse the bin
  range.
- The frame time is rounded, in `init()` too: at 8 kHz with 16-sample
  frames a measured 8001 Hz truncated 2 ms to 1 ms, under the health
  check's axis interval.
- `SIM_IMU_RATE_ERR` (SITL var_ins 54): the simulated IMUs sample that
  many percent fast or slow, held to +-5, while registering the nominal
  rate. 53 is #32471's SIM_ACC_VRF, on master as on the SFD beta.

## Evidence

Tier 1 (the motivation, 2026-12-17): a 6-inch quad with a 4 kHz gyro
reported "FFT: calibrated 4.0KHz/3.9Hz/93.8Hz" at window 512 and 128
samples a frame. 3000/93.8 is a 32 ms frame, and `128*1000/rate`
truncates to 32 only for a rate of 4000 Hz or less, while the INS
measured 4059 Hz: the FFT read 1.5% low. Not yet flown with the change.

Tier 2 (SITL, 2026-12-17), `GyroFFTSampleRate`, SIM_IMU_RATE_ERR 3, a
250 Hz tone, arming after the INS's 30 s convergence:

| Build | IMU1 (1030 Hz measured) | IMU2 alone, primary (783 Hz) |
|---|---|---|
| this PR | 250.0 Hz | 250.0 Hz |
| AP_GyroFFT.cpp from master | 242.0 Hz, fails | |
| reading `get_raw_gyro_rate_hz()` instead | 249.0 Hz | 329.0 Hz, fails |

- Before the test armed after the convergence it read 249.0 Hz: the INS
  closes 20% of the error a second, and the FFT stops following when armed.
- GyroFFT, GyroFFTHarmonic, GyroFFTAverage, GyroFFTContinuousAveraging,
  GyroFFTPostFilter and GyroFFTMotorNoiseCheck pass.
- Every commit builds SITL copter with HAL_INS_TEMPERATURE_CAL_ENABLE 0;
  the first version declared the SITL member inside that guard and failed
  to build there ("has no member named 'imu_rate_err_pct'").

## Review (2026-12-17), what was left and why

Four Claude reviewers and three Codex rounds. Fixed: the TEMPCAL guard,
index 53, the unbounded parameter, the race with the FFT thread, the
primary-versus-first-usable rate, the truncated frame time, the reversed
bin range, and a test that passed on no FTN1 messages or a NaN median.
Answered in the body's detail section rather than changed:

- The FFT thread clears `_analysis_started` without the semaphore. The
  pre-arm self-test already relies on that handoff to know when the main
  thread may use the FFT state; the update reads it under the semaphore,
  and the thread can only set it under the semaphore.
- The thread's sleep reads `_fft_sampling_rate_hz` unlocked: an aligned
  uint16_t that sets one sleep's length.
- The INS publishes its measured rate as a plain float written on the
  backend thread, as Copter's rate thread already reads it.
- A primary switch in flight moves the FFT to another IMU's samples at
  the rate it had at arming: as before this PR, which fixes nothing armed.
- FFT_MAXHZ is still clamped to 0.48 of the rate in RAM, so a dip in the
  measured rate can lower it for the boot when set within a few percent
  of the limit.

Found and not fixed here (master too): FFT_MINHZ set above FFT_MAXHZ
reverses the bin range, and `DSP::step_cmplx_mag()` stores the negative
length in a uint16_t, so `find_peaks()` reads and writes past its
buffers. A parameter-reachable memory bug for its own PR.

## Flight (tier 1, 2026-12-17)

The same 6-inch quad as the motivation, on a 4.7 beta that carries this
branch's six commits, armed 92 s after boot. Its "FFT: calibrated" message
read 4.0KHz/4.0Hz/93.8Hz, against 4.0KHz/3.9Hz/93.8Hz before. The middle
figure is half the bin width, the rate over 1024 at window 512: 3.9 Hz is
the nominal 4000 Hz, and 4.0 Hz needs at least about 4045 Hz, against the
4059 Hz the INS measured. The message prints at the self-test, early after
boot, so it shows the rate the FFT had taken by then; nothing logged the
rate it held at arming. No notch followed the FFT on this flight.

