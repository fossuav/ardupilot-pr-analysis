### Summary

If your IMU's sample clock runs off its nominal rate, every frequency the in-flight FFT reports is off by the same error, and so is the harmonic notch it drives. A 6-inch quad with an IMU sampling at 4059 Hz against a nominal 4000 Hz had its FFT read 1.5% low. AP_GyroFFT took the gyro's rate once at boot, before the INS had measured it, and kept it. It now follows the INS's measured rate while disarmed.

### Classification & Testing (check all that apply and add your own)

- [ ] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested manually, description below (e.g. SITL)
- [ ] Tested on hardware
- [ ] Logs attached
- [ ] Logs available on request

Not applicable:
- :x: Non-functional change
- :x: No-binary change
- :x: Infrastructure change (e.g. unit tests, helper scripts)

Testing:
- New SITL parameter `SIM_IMU_RATE_ERR`: the simulated IMUs sample that many percent fast or slow while registering their nominal rate, as a sensor with an off-nominal clock does. Unchanged at the default of 0.
- New autotest `GyroFFTSampleRate`: IMU clocks 3% fast, a 250 Hz tone, first on IMU1 and then on IMU2 alone (760 Hz in SITL) with EKF3 core 1, and so IMU2, primary. The FFT reads 250.0 Hz on both. Without the AP_GyroFFT change IMU1 reads 242.0 Hz; reading the first usable gyro's rate rather than the primary's, IMU2 reads 329.0 Hz. Both fail the test.
- `GyroFFT`, `GyroFFTHarmonic`, `GyroFFTAverage`, `GyroFFTContinuousAveraging`, `GyroFFTPostFilter` and `GyroFFTMotorNoiseCheck` pass.
- SITL builds with `HAL_INS_TEMPERATURE_CAL_ENABLE` 0.

### Description

The boot message gives it away: "FFT: calibrated 4.0KHz/3.9Hz/93.8Hz" on that quad (window 512, 128 samples a frame) implies a 32 ms frame, which only a rate of 4000 Hz or less gives, while the INS measured 4059 Hz.

`update_parameters()` already runs once a second while disarmed, under the FFT's semaphore. When sampling at the raw gyro rate (`FFT_SAMPLE_MODE` 0) it now takes the measured rate of the gyro the FFT reads and moves the bin width and frame time with it before the analysed bins are recomputed. Armed, nothing changes, so the notch does not move under a flying vehicle. A vehicle whose IMU runs at its nominal rate sees no change.

Detail for reviewers, not needed to review the change in outline:
- The FFT thread reads the bin width outside the semaphore while it analyses a frame, so the update skips a second when a frame is in progress (`_analysis_started`, which the thread sets under the semaphore before it starts a frame). A frame never sees the width change, and the next one copies a consistent configuration.
- The FFT reads the primary gyro's window, but `get_raw_gyro_rate_hz()` returns the first usable gyro's rate, which differs once the AHRS picks another primary. A new accessor, `get_raw_gyro_window_rate_hz()`, gives the rate of the gyro whose window the FFT reads.
- The frame time is rounded rather than truncated, here and in `init()`: at 8 kHz with 16-sample frames, a measured 8001 Hz would otherwise turn a 2 ms frame into 1 ms and fail the FFT's health timeout.
- A rate whose Nyquist cap (0.48 of the rate, as `FFT_MAXHZ` is clamped) would fall below `FFT_MINHZ` is not taken: the start bin would pass the end bin and leave no bins to search.
- The INS converges on the measured rate over its first 30 s (`HAL_INS_CONVERGANCE_MS`), closing 20% of the error a second. A vehicle armed sooner keeps what is left of the error, 0.8^t of it after t seconds, until it disarms. The test waits out the 30 s for that reason.
- Left as they are, as before this change: the FFT thread clears `_analysis_started` without the semaphore, the handoff the pre-arm self-test already relies on to know when it may use the FFT state; the thread's sleep reads the rate outside it, which sets one sleep's length; and the INS publishes the measured rate as a plain float, as Copter's rate thread reads it. A primary switch in flight still moves the FFT to another IMU's samples at the rate it had at arming, and a primary whose Nyquist cap is below `FFT_MINHZ` keeps the previous rate, as it kept the boot rate before. The output smoothing filters keep the cutoffs set from the boot rate. `FFT_MAXHZ` is still clamped to 0.48 of the rate in RAM, so a dip in the measured rate can lower it for that boot when it is set within a few percent of the limit.
