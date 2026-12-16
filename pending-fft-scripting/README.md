# Lua access to the gyro FFT's peaks and spectrum (AP_GyroFFT, AP_Scripting)

Not a PR yet: on Andy's instruction it is not opened yet, and it goes onto
the SFD beta as a topup to be tested. Branch `pr-fft-lua` off master `b8362e4470` (2026-12-15),
reviewed at pre-squash head `fe65852eb6` (backup branch
`pre-squash/pr-fft-lua-20261215`), squashed 2026-12-16 to `a93d1e8d73`,
six commits, tree identical.

## Status (one line)

Two full `/pr-review` rounds and a quick third, 2026-12-15: round 1
REQUEST CHANGES (17 findings), all fixed or answered; round 2 found the
commit order, a truncated test field and an untested power path, all
fixed; round 3 docs and a Lua scratch allocation, fixed. Waiting on a
squash, the SFD beta topup and a flight.

## What it does

- `fft` binds AP_GyroFFT's per-axis results under its semaphore:
  `analysis_enabled`, `get_num_tracked_peaks(axis)`, and per peak (0 the
  centre, 1 and 2 the shoulders, numbered by strength as in FTN2)
  `get_noise_center_freq_hz`, `get_center_freq_energy`,
  `get_noise_center_bandwidth_hz`, plus `get_raw_noise_harmonic_fit`.
- `fft:get_spectrum(axis)` returns a table of bin powers from FFT_MINHZ
  to FFT_MAXHZ (below Nyquist), the first bin's frequency, the bin width
  and the time of the FFT, or nil.
- The FFT thread copies the axis it has just analysed into a buffer the
  first `get_spectrum()` allocates (3 x bin count floats, 3 KB at window
  512). Before that it does nothing. The copy is the axis's own single
  FFT, scaled for the window as the engine scales it without averaging.
- `AP_GYROFFT_SCRIPTING_ENABLED` (new `AP_GyroFFT_config.h`, build option
  `SCRIPTING_BINDING_GYROFFT`) compiles it out; on by default where both
  `HAL_GYROFFT_ENABLED` and `AP_EXTERNAL_BINDING_ENABLED` are, and an
  `#error` if forced on without the FFT.
- First commit: the binding generator copied an enum or userdata result
  through a const reference after giving the singleton's semaphore. It now
  copies while the semaphore is held. Unit test
  `test_result_copied_inside_semaphore`, which fails with the change
  reverted.

## Evidence (tier 2, SITL, 2026-12-15)

Rounds 1-2 on the pre-squash head `ccf8a01a97`; FFTScripting and the docs
check re-run on `fe65852eb6`, whose tree the squashed `a93d1e8d73` matches.

- FFTScripting: tones at bins 32/24/40 (250, 187.5, 312.5 Hz at 1 kHz,
  window 128), `SIM_GYR1_RND` 20. With FFT_NUM_FRAMES 0 and 4 each axis's
  strongest bin is its tone; power 1.86e4 / 1.82e4 / 1.89e4 in both legs;
  the tone is 1.39e3 / 5.72e3 / 8.11e3 times the strongest bin more than
  two bins away; 53 bins from 46.88 Hz at 7.812 Hz; age 10-25 ms.
- Broken on purpose, the test fails:
  - spectrum from `get_freq_bin()` (the engine's shared average): strongest
    bins {0: 32, 1: 32, 2: 40}; the ratio read 1.01 in flight, and axis 0
    sat on its own tone 32 times, so a chance match was possible without
    the ratio check;
  - averaged path's window scale dropped: power 1.92e4 against 3.87e7.
- GyroFFT, FFTScripting, GyroFFTHarmonic pass together.
- Builds pass: SITL copter with `AP_GYROFFT_SCRIPTING_ENABLED 0`,
  `HAL_GYROFFT_ENABLED 0`, `AP_SCRIPTING_LUA_ENABLED 0`; plane;
  sitl_periph_PPP AP_Periph; MatekH743 copter. Forced on without the FFT
  stops at the `#error`.
- Each of the six squashed commits builds SITL copter and the
  sitl_periph_PPP AP_Periph (2026-12-16); CI's branch-conventions check
  passes on `a93d1e8d73`.
- Flash on MatekH743 copter: +1624 bytes on the first version, +1592 after
  round 1 (96 from the generator fix).
- Docs regenerated from code match `docs.lua`; luacheck and flake8 clean;
  generator tests 7/7.

## Review rounds

### Round 1 (5 Claude reviewers, 5 Codex cold reads), REQUEST CHANGES

| # | Finding | Disposition |
|---|---|---|
| 1 | sitl_periph_PPP failed to link (Lua on, AP_GyroFFT not in AP_Periph) | `HAL_GYROFFT_ENABLED 0` in its hwdef, in a commit ahead of the bindings |
| 2 | Test injected one tone on all axes, read only roll | Distinct tone per axis, every axis checked |
| 3 | With FFT_NUM_FRAMES the spectrum came from the shared average, mixing axes | Publish the axis's own FFT, scaled for the window |
| 4 | Weighted centre frequency's fallback reads main-thread throttle state | Not bound |
| 5 | Learned FFT_*_HOVER/THR_REF leaked to later tests | `context_preserve_parameters` |
| 6 | Docs: peaks 1/2 called lower/upper in frequency; notch always on peak 0 | Rewritten |
| 7 | Energy said to be in bin units | Rewritten: peak-bin power x bandwidth x 5/6, filtered |
| 8 | Weighted frequency and harmonic fit misdescribed | Weighted not bound; fit rewritten |
| 9 | SNR stored in DSP peak order, not tracked order | Not bound |
| 10 | No way to tell if analysing or an axis's peaks live | `analysis_enabled`, `get_num_tracked_peaks` |
| 11 | Guarded by the Lua define, no define of its own | `AP_GYROFFT_SCRIPTING_ENABLED` and build option (Andy's decision) |
| 12 | Semaphore taken every FFT cycle with no script | Nothing until the first request |
| 13 | calloc and GCS text under the semaphore; retried every call | Outside the lock; one warning, no retry |
| 14 | Empty bin range left the old count | Count set to 0 |
| 15 | Max-bins comment off by one; memcpy to null at 0 | Fixed |
| 16 | Test: no exact bin count, neighbour-bin tolerance, NaN-passing checks, speedup, fixed delay, RTL | Exact count, NaN-safe checks, speedup 8, event wait, forced disarm. A one-bin tolerance on the strongest bin is kept: SITL timing put a tone a bin low; the tones are 8 bins apart |
| 17 | Generator change untested; comment too long | Unit test, one-line comment |

Codex's "boot race" (scripting reads `_state` before init) was refuted:
`_state` is set before `_initialized`. Its objection to `Vector3`
indexing was dismissed as project practice. The round-2 audit found
1-15 and 17 CLOSED, 16 PARTIAL (the kept one-bin tolerance, above).

### Round 2 (Claude reviewer on the fix commits, Codex cold read and audit)

| Finding | Disposition |
|---|---|
| hwdef commit after the bindings commit: the stack does not link in between | Reordered in the squash |
| `fixup!` subjects | Squashed |
| A 50-character STATUSTEXT could cut the age (1200 ms read as 120) | Reports split and kept under 45 characters |
| Refresh comment said 96 ms; each axis has its own window, so 32 ms | Fixed; limit 3 frames |
| No bin power checked: a wrong or missing scale, or a chance match of a mixed spectrum, would pass | Peak-to-next ratio >= 100 and power agreeing within 2x across the two legs, both shown to fail when broken (above) |
| FFT thread read `_spectrum` outside the semaphore | Copied under the lock `run_cycle` already takes |
| `#error` missing when forced on without the FFT; config header reached `lua_bindings.cpp` only indirectly | Added both |
| Docs: harmonic fit "2 if one harmonic" and "100 means none"; numbering cause; nil cases; lost-peak bandwidth; analysis pauses; multi-source notch | Rewritten |
| Commit messages stale after the fixes | Reworded in the squash |
| A failed allocation is never retried | Declined: retrying meant calloc on every call (round 1 #13); documented "until a reboot" |
| `analysis_enabled()` read from Lua while `init()` sets the flags without the lock | Declined: set once at boot, before which Lua reads false; `_state` is set first |

### Round 3 (Codex cold read of the round-2 fixups), quick

| Finding | Disposition |
|---|---|
| `fixup!` and `amend!` subjects | Squashed |
| Multi-Source follows up to three peaks, not all three | Docs fixed |
| Bin centres span 46.875-453.125 Hz for 50-450 Hz | Docs: "the bins covering" |
| `get_spectrum()` keeps the last spectrum while analysis pauses | Docs: compare its time with `millis()` |
| After a failed native allocation every call still allocated Lua scratch | `get_spectrum_max_bins()` returns 0 once it has failed |
| Docs promised nil when FFT_MINHZ/FFT_MAXHZ leave no bins | Removed: that case only arises where the engine's range wraps first (pre-existing, below) |
| `analysis_enabled()` flags at boot; `_thread_state` race | As round 2; pre-existing |
| `Vector3` indexing | As round 1, project practice |
| Test reads peak 0 only | Declined: the getters are generated with their argument range-checked, and one tone per axis gives the shoulders nothing to discriminate |
| Reports of one kind may pair with another's from a different second | Declined: every check reads a single report |
| Power compared on one sample a flight; tone amplitude follows throttle | Declined: measured 1.00 between the flights; 2x allows a 41% amplitude change; leg 0 is the engine's own scaled bins |
| ReplayGyroFFT example cannot build on sitl_periph_PPP | Declined: CI builds only `bin/AP_Periph` there, and sitl_periph_universal already turns the FFT off |

## Pre-existing, found by the reviews, not fixed here

- `_thread_state` is copied to `_global_state` under `_sem`, but the FFT
  thread writes `_thread_state._health` / `_health_ms` outside it: a torn
  copy is possible.
- The engine's sliding window is shared by the three axes and sums S-1
  frames, not S, so with FFT_NUM_FRAMES set its own peaks mix the axes.
- `_missed_cycles` is uint8 and incremented on every miss: after 256
  misses it wraps and a lost peak is carried again for five frames.
- With FFT_MINHZ above FFT_MAXHZ's bin, `fft_analyse()` can wrap its
  `uint16_t` range before `run_cycle` sees the empty range.
- SNR is stored in DSP peak order, so after a peak swap it is
  misindexed against the tracked peaks.
- The notch-tune averaging and `ahrs:get_accel` / GPS getter races noted
  in round 1.

## Reproduce

```
git checkout pr-fft-lua
./waf configure --board sitl && ./waf copter
Tools/autotest/autotest.py test.Copter.FFTScripting
cd libraries/AP_Scripting/generator && python3 tests/test_generator.py
```

To break it: in `AP_GyroFFT::publish_spectrum` copy
`_state->get_freq_bin(i)` instead (mixed axes), or set `window_scale` to
1.0f (scaling); FFTScripting fails both.

## PR body draft

[PR_BODY.md](PR_BODY.md)
