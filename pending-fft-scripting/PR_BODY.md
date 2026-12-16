### Summary

Gives Lua scripts the gyro FFT's noise analysis: what it tracks on each axis, and each axis's spectrum. A script can then do its own in-flight noise analysis and act on it (move a notch, warn, change mode) through bindings that already exist.

### Classification & Testing (check all that apply and add your own)

- [ ] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [ ] Tested manually, description below (e.g. SITL)
- [ ] Tested on hardware
- [ ] Logs attached
- [ ] Logs available on request

Not applicable:

- :x: Non-functional change
- :x: No-binary change
- :x: Infrastructure change (e.g. unit tests, helper scripts)

Testing:

- FFTScripting puts a different tone on each axis (250, 187.5 and 312.5Hz, each at a bin centre) and flies with FFT_NUM_FRAMES 0 and 4. Through the bindings each axis's spectrum peaks on its own tone at 1400-8100 times the next peak, with 53 bins of 7.8Hz covering FFT_MINHZ to FFT_MAXHZ, the newest 10-25ms old, and the tone's power is the same in both flights. The test fails if the spectrum is taken from the engine's averaged window (the axes mix, and the peak is 1.01 times the next) or if the window scale is dropped there (1.92e4 against 3.87e7).
- GyroFFT and GyroFFTHarmonic pass unchanged. Builds with SCRIPTING_BINDING_GYROFFT, the FFT or Lua off, and sitl_periph_PPP's AP_Periph.
- Flash: +1592 bytes on MatekH743 copter, 96 of them from the generator fix. SCRIPTING_BINDING_GYROFFT compiles it out, and the FFT itself is only built on boards over 1MB.

### Description

`fft` binds AP_GyroFFT's per-axis results under its semaphore: whether it is analysing, how many peaks are live, the frequency, energy and bandwidth of each of the three tracked peaks, and the harmonic fit.

`fft:get_spectrum(axis)` returns the power in each bin of the axis's latest FFT from FFT_MINHZ to FFT_MAXHZ, with the first bin's frequency, the bin width and when it was computed. The engine overwrites its bins with every axis, so once a script first asks, the FFT thread copies each axis's bins after its analysis, and the binding copies an axis out in one go so its bins all come from one FFT. Nothing is allocated or copied until a script asks; after that it costs 12 bytes per bin (3KB at the largest window).

The first commit fixes the binding generator. An enum or userdata result returned by reference was copied to Lua after the singleton's semaphore was given, so a getter returning guarded state, as these and `AP_AHRS::get_gyro()` do, raced the thread updating it. The copy now happens while the semaphore is held.

Detail for reviewers, not needed to review the change in outline:

- The spectrum is each axis's own FFT, not FFT_NUM_FRAMES's average. The engine averages in one window that the three axes share in turn, so its average mixes them; with FFT_NUM_FRAMES set the engine's own peaks have the same problem, which is left for a separate issue.
- Not bound: the signal to noise getter, as the FFT stores SNR in its own peak order rather than the tracked one, and the weighted centre frequency, whose fallback reads the motors' throttle on the main thread.
- A failed allocation warns once and is not retried until a reboot, rather than calling calloc on every script call.
