# Lua access to the gyro FFT's spectrum (AP_GyroFFT, AP_Scripting)

Not a PR yet: on Andy's instruction it is not opened yet. Branch
`pr-fft-spectrum-v2` stacks on `pending-fft-axis-average`
(`pr-fft-axis-average`), five commits, head `0df1d8188c`; pre-review
branch kept as `pre-review/pr-fft-spectrum-v2-20261216`. The binding generator fix that
was its first commit is now `pending-scripting-copy-result`. The first
design (`pr-fft-lua`, peaks and spectrum, on the SFD beta as topup2) is
recorded below as history.

## Status (one line)

2026-12-16: cut to the spectrum alone and moved onto the engine fix.
The review of the cut-down version (`pr-fft-spectrum`) found its own
running sum shared by every script and consumed by whichever read first,
and a test that did not prove averaging; Andy chose the engine fix, so
the binding now copies the engine's per-axis average without consuming
it. One full `/pr-review` of the rebuilt pair, every finding fixed or
answered below. Unflown.

## What it does

- `fft:get_spectrum(axis)` returns a table of the power in each bin from
  FFT_MINHZ to FFT_MAXHZ (below Nyquist), the first bin's frequency, the
  bin width, when it was produced and a count of spectra since a script
  first asked. It is the spectrum the FFT finds its peaks in: with
  FFT_NUM_FRAMES set, that axis's mean of its last frames. Reading does
  not consume it. `fft:analysis_enabled()` is bound too.
- Nothing is allocated or copied until a script first asks; then the FFT
  thread copies each axis it analyses under the FFT semaphore into 3 x
  bin count floats (3 KB at window 512) until reboot, clamped at zero.
- `AP_GYROFFT_SCRIPTING_ENABLED` (`AP_GyroFFT_config.h`, build option
  `SCRIPTING_BINDING_GYROFFT`) compiles it out; on where both the FFT and
  external bindings are, with an `#error` if forced on without them.

## Evidence (tier 2, SITL, 2026-12-16)

- FFTScripting, tones of 250, 187.5 and 312.5 Hz on roll, pitch and yaw
  (bins 32, 24, 40), legs FFT_NUM_FRAMES 0 and 8: every report on its
  own tone, 1.5e3-2.0e4 times the next peak, power 1.9e4 in both legs,
  at most 34 ms old, 31-32 new spectra a report, a second read the same.
  How much a floor bin changes between reports, |new - old| / (new +
  old), median over bins and reports: 0.47-0.51 for one FFT (0.5 in
  theory: the ratio of two exponentials is uniform) and 0.20-0.24 for
  the mean of 8 (0.22 simulated). Threshold at the midpoint, 0.36.
- Broken on purpose, it fails: copy of the latest frame (tone power
  1.9e4 against 3.9e7); a read that consumes (second read differs); a
  copy frozen after 100 frames; a count that does not count; a count
  that is a clock (983-1024 a report); the axes sharing one average.
- Before the threshold moved to the midpoint, a first run at
  FFT_NUM_FRAMES 4 read 0.34-0.36 against 0.4, too close; 8 frames read
  0.21-0.25. The spread of the floor across bins was tried first and
  dropped: roll's floor has a fixed shape (spread 1.8 both ways).
- Builds: every commit SITL copter and sitl_periph_PPP; binding off; FFT
  off; forced on stops at the `#error`; plane; docs check; Lua language
  check and luacheck clean.
- MatekH743 copter: +936 bytes on the engine fix, +1360 against master.
- The SFD static notch tuner applet passes its SITL test on this branch
  and on the beta's older binding.

## Review (2026-12-16)

Claude reviewers on the AP_GyroFFT and binding commits and on the whole
diff, a Codex cold read. No must-fix.

| Finding | Disposition |
|---|---|
| Comments long and repeated across the .cpp, the binding and docs.lua | Trimmed; the binding's is one line |
| Tools commit (feature symbol) ahead of the commit that calls it | Moved after the binding |
| Count documented as "produced"; it counts copies since a script asked | Docs say so |
| `get_integer()` narrowed implicitly | `static_cast<uint8_t>` |
| Buffer passed as a parameter as well as held as a member | The copy reads the member under the semaphore |
| Floor-change threshold 0.4 too close to one FFT's 1st percentile (about 0.415 for SITL's floor) | Midpoint of 0.5 and 0.22 |
| Non-consuming reads untested | Script reads roll twice and reports; test fails on a mismatch |
| 5 reports accepted where the derivation assumed 10 | At least 8 |
| Frozen spectrum passed; clock as count passed; median hid axis mix-ups | Floor change above 0.1; new spectra at most 3x the FFT's rate; every report within a bin of its tone |
| Running average can round a quiet bin below zero (Codex) | Copy clamps at zero |
| Pre- or post-filter not said | Docs |
| Test setup copied from the engine PR's test | `set_gyro_fft_tones()` |
| Nothing in the PR uses the API but the test | The PR says what does; no example added |
| Copy runs until reboot once asked | Stated; freeing it would need state for little gain |
| Lua scratch is a full window's bins even for a narrow band | Left: one allocation a call, collected |
| `analysis_enabled()` read at boot while `init()` sets its flags | As before: set once, `_state` first |

Codex audit of the fixes: 12 of 16 CLOSED. PARTIAL: the .cpp comment
still repeated docs.lua (trimmed further); the re-read could pass
without ever seeing the same count twice, and an older count read as
"ok" (now "ok" needs the same count and bins and the test waits for
one, "newer" is ignored, anything else fails: 104 of 104 re-reads
were the same count); the report minimum is 8 not 10 (kept: the
midpoint threshold has margin at 8). OPEN: nil-able returns for LuaLS,
refuted by running the language check (clean). New, fixed: negative
counts or ages fell out of the regex unread (now parsed and bounded);
the peak ratio was checked as a median (now every report; lowest 805
against 100); the docs said "after the filters" where the tap is
after the notches that do not follow the FFT, and promised a mean
even when averaging could not be allocated.

## The first design (2026-12-15), superseded

### Evidence for the first design (tier 2, SITL, 2026-12-15)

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

### Review rounds of the first design

#### Round 1 (5 Claude reviewers, 5 Codex cold reads), REQUEST CHANGES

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

#### Round 2 (Claude reviewer on the fix commits, Codex cold read and audit)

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

#### Round 3 (Codex cold read of the round-2 fixups), quick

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

### Pre-existing, found by those reviews

- `_thread_state` is copied to `_global_state` under `_sem`, but the FFT
  thread writes `_thread_state._health` / `_health_ms` outside it: a torn
  copy is possible.
- The engine's sliding window is shared by the three axes and sums S-1
  frames, not S, so with FFT_NUM_FRAMES set its own peaks mix the axes.
  Fixed by `pending-fft-axis-average`, with the notch-tune averaging.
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
git checkout pr-fft-spectrum-v2
./waf configure --board sitl && ./waf copter
Tools/autotest/autotest.py test.Copter.FFTScripting
```

To break it, in `AP_GyroFFT::copy_script_spectrum()` copy
`_state->_freq_bins[i]` (latest frame) or stop counting
`_script_frames`; FFTScripting fails both.

## PR body draft

[PR_BODY.md](PR_BODY.md)
