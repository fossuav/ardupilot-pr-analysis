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
- New unit test `test_dsp_average`: the mean of the last N frames, and signals averaged apart. On master it reads 5.0 for a mean of 7.0; it also fails if the signals share one slice counter.
- `GyroFFT`, `GyroFFTHarmonic`, `GyroFFTAverage`, `GyroFFTContinuousAveraging`, `GyroFFTPostFilter` and `GyroFFTMotorNoiseCheck` pass.
- 424 bytes on MatekH743 copter.

### Description

With `FFT_NUM_FRAMES` set, users will see:
- each axis's average spans N of its own frames, three times as many FFT cycles as before, so the notch follows a changing frequency more slowly; a third of an old value gives the same lag (2 averaged nothing before, so 0 is the old behaviour there);
- averaged powers (FTN2 `En*`) rise by N/(N-1);
- the averaging memory triples, to about 4 KB at window 128 and 4 frames, 28 KB at 512 and 8. If it cannot be allocated, averaging is turned off with a warning.

The default, 0, is unchanged.

Detail for reviewers, not needed to review the change in outline:
- `set_num_signals()` and `select_signal()` in AP_HAL's DSP give a state a window per signal without touching any HAL backend. Passing the count to `fft_init()` would avoid the one reallocation at init, but changes every backend's `fft_init()`.
- The notch tune (RCx_OPTION 162) summed into the sliding average's buffer and multiplied it by its frame count, which left the in-flight average wrong for the rest of the boot. It has its own buffer now, cleared at the start, and divides.
- `init()` sized the FFT frame before the memory check could shrink the window, which left the noise calibration with no cycles and pre-arm stuck at "FFT calibrating noise". This predates the change, but counting the larger averaging memory makes it easier to reach, so the frame is now sized after the check. The check counts the averaging at its real size, half a window per frame.
- The boot noise reference waits until each axis's window is full; learnt from a part-empty average it read up to 5 dB low.
- The pre-arm self-test selects the axis it reports as.
- Not flown yet: the change alters what an FFT-driven notch follows whenever `FFT_NUM_FRAMES` is set, so it wants a flight with averaging on before it leaves draft.
