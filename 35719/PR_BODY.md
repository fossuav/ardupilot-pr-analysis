### Summary

If you set `FFT_NUM_FRAMES` to steady the in-flight FFT, each gyro axis's peaks, and the harmonic notch they drive, come from an average of all three axes' spectra, not that axis's own. The FFT analyses roll, pitch and yaw in turn through one FFT state, and the sliding window was shared. Each axis now has its own window. The average itself also covered one frame fewer than asked, and at `FFT_NUM_FRAMES` 2 none at all; it is now the mean of the last N frames.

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
- New autotest `GyroFFTAverageAxes`: a different tone on each axis, `FFT_NUM_FRAMES` 3. Each axis's FTN2 centre peak sits within 2.5 Hz of its own tone; on master yaw centres on pitch's 187.5 Hz tone and the test fails.
- New unit test `test_dsp_average`: the mean of the last N frames, and axes averaged apart. On master it reads 5.0 for a mean of 7.0; it also fails if the axes share one slice counter.
- `GyroFFT`, `GyroFFTHarmonic`, `GyroFFTAverage`, `GyroFFTContinuousAveraging`, `GyroFFTPostFilter` and `GyroFFTMotorNoiseCheck` pass.
- 196 bytes on MatekH743 copter.

### Description

With `FFT_NUM_FRAMES` set, users will see:
- for the same setting each axis's average reaches about three times as many FFT cycles back, so the notch follows a changing frequency more slowly;
- averaged powers (FTN2 `En*`) rise by N/(N-1);
- the averaging memory triples, to about 4 KB at window 128 and 4 frames, 28 KB at 512 and 8. If it cannot be allocated, averaging is turned off with a warning.

The default, 0, is unchanged. Where the noise is the same on every axis, as motor noise usually is, the old blended average was already close to each axis's own, so for most users what changes is the lag. It matters most where the axes differ: a frame resonance on one axis, yaw, or `FFT_HMNC_PEAK` 4 and 5, which pick roll or pitch alone.

Detail for reviewers, not needed to review the change in outline:
- The FFT state allocates a window and an average for each of the three axes where it allocated the one before, and AP_GyroFFT calls `select_axis()` before each frame, so no HAL backend changes. If either cannot be allocated, both are freed and averaging is off.
- `init()` sized the FFT frame before the memory check could shrink the window, which left the noise calibration with no cycles and pre-arm stuck at "FFT calibrating noise". This predates the change, but counting the larger averaging memory makes it easier to reach, so the frame is now sized after the check. The check counts the averaging at its real size, half a window per frame.
- The boot noise reference waits until each axis's window is full; learnt from a part-empty average it read up to 5 dB low.
- The pre-arm self-test selects the axis it reports as.
- Not flown yet: the change alters what an FFT-driven notch follows whenever `FFT_NUM_FRAMES` is set, so it wants a flight with averaging on before it leaves draft.
