### Summary

Lets a Lua script read the gyro FFT's spectrum of each axis, so in-flight noise analysis, such as placing a static notch on a frame resonance or checking a filter's effect, can be done in a script rather than in firmware. Stacks on #AXIS_PR, which makes `FFT_NUM_FRAMES` average each axis on its own.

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
- New autotest `FFTScripting`: a different tone on each gyro axis, read from Lua without averaging and with `FFT_NUM_FRAMES` 8. Each axis shows its own tone, at most 34 ms old, 31-32 new spectra a second, and a second read gets the same spectrum. A floor bin changes between reports by 0.47-0.51 for one FFT (0.5 in theory) and 0.20-0.24 for the mean of 8. It fails if the copy takes the latest frame, a read consumes it, it freezes, the count does not count or counts time, or the axes share one average.
- Builds with the binding off, the FFT off, Plane and `sitl_periph_PPP`; forced on without the FFT it stops at the `#error`; the Lua docs and language checks pass.
- 936 bytes on MatekH743 copter on top of #AXIS_PR. Nothing on 1 MB boards, which build neither Lua nor the FFT.

### Description

`fft:get_spectrum(axis)` returns a table of the power in each bin from `FFT_MINHZ` to `FFT_MAXHZ`, with the first bin's frequency, the bin width, when it was produced, and a count of spectra. It is the spectrum the FFT finds its peaks in, so with `FFT_NUM_FRAMES` set it is that axis's mean of its last frames. Reading does not consume it: any number of scripts can read it, and the count tells a new one from one already read. `fft:analysis_enabled()` says whether the FFT is running.

Nothing is allocated or copied until a script first asks. From then until reboot, the FFT thread copies each axis it analyses, under the FFT's semaphore, into a buffer of three windows' bins (3 KB at window 512). The binding copies them out under the semaphore into Lua scratch memory and builds the table once it is released, so a Lua memory error cannot leave the semaphore held. `AP_GYROFFT_SCRIPTING_ENABLED` compiles it out; it is on where both the FFT and external bindings are built.

Detail for reviewers, not needed to review the change in outline:
- The first user is an applet that searches a hover's spectra for a resonance clear of the motor bands and places a static notch on it; it is not part of this PR.
- `analysis_enabled` is a generated method partly because the generator only emits `check_AP_GyroFFT`, which the manual binding uses, for a singleton with at least one generated method.
- The engine's running average can round a quiet bin a hair below zero; the copy clamps at zero, as a power is never negative.
- `sitl_periph_PPP` enables Lua but does not link AP_GyroFFT, so the FFT is turned off there, as ChibiOS periph builds already do.
