# PR #35719 - Per-axis FFT_NUM_FRAMES averaging, and fixes to the average (AP_HAL, AP_GyroFFT)

Opened as a draft 2026-12-16 from `andyp1per:pr-fft-axis-average`, off
master `b8362e4470`, at `85e1facefa` (seven commits); reworked the same
day on Andy's comments to six commits and force-pushed as `6841bc7fbe`
(leased to `85e1facefa`), body updated. `pending-fft-scripting` stacks on it. Earlier heads are
kept as `pre-review/` and `pre-redesign/pr-fft-axis-average-20261216`.

## Status (one line)

Written 2026-12-16 after the review of the Lua spectrum binding found its
own running sum shared by every script, and Andy chose to fix the engine
so the binding could expose the engine's average ("the engine fix is
going to be better all round"). One full `/pr-review` (5 Claude
reviewers across both PRs, 3 Codex cold reads), every finding fixed or
answered below, the branch rebuilt in the reviewed order. Opened as
draft #35719 at `85e1facefa` (unflown: it leaves draft after a flight
with averaging on); CI and the review bot not yet seen.

Andy's comments on the draft, 2026-12-16: "Isn't MAX_SIGNALS just the
number of axes?" and "You seem to have references to notch tune - you
shouldn't". Reworked: the FFT state allocates a window and an average
per axis in its constructor (`NUM_AXES`, as AP_HAL cannot see
`XYZ_AXIS_COUNT`) and AP_GyroFFT calls `select_axis()`;
`set_num_signals()`, its reallocation and the signal count are gone, and
so is the notch-tune commit, leaving master's tune code untouched.
+424 B became +196 B. Asked whether it fixes a real bug: #20296 (2022,
which added the window) means a Welch average of the last N frames of
one signal ("x is the number of frames to average over"; the self-test
feeds N frames "to not bias the result"), so both the N-1 window and the
blended axes are bugs against it; but with the same motor noise on
every axis the blend was close to each axis's own, so the body now says
the main change for most users is the lag, and where the axes differ
it matters.

2026-12-17: flown, with averaging on, on the 4.7 beta that carries it
(tier 1, below): the flight the draft was waiting for. Leaving draft is
Andy's call.

## What it does

- The gyro FFT analyses roll, pitch and yaw in turn through one FFT
  state, and the FFT_NUM_FRAMES sliding window was shared, so each
  axis's average (and its peaks, and the harmonic notch) held whichever
  axes came last. Each FFT state allocates a window and an average per
  axis where it allocated the one before; AP_GyroFFT selects the axis
  before each frame and in its self-test.
- The sliding update wrote the current slice and took the next one out,
  so each frame left one frame early: the average was the last N-1
  frames over N, and at FFT_NUM_FRAMES 2 the latest frame halved.
- Pre-existing, made easier to reach by the larger memory count: `init()`
  sized the FFT frame before the memory check could shrink the window,
  leaving the noise calibration no cycles and pre-arm stuck at "FFT
  calibrating noise". The frame is sized after the check.
- The boot noise reference waits until each axis's window is full.

User-visible with FFT_NUM_FRAMES set: an axis's average reaches about
three times as many FFT cycles back,
averaged powers rise by N/(N-1), and the averaging memory triples (about
4 KB at window 128 and 4 frames, 28 KB at 512 and 8). Default 0
unchanged.

## Evidence (tier 2, SITL and unit test, 2026-12-16)

- `GyroFFTAverageAxes`: tones of 250, 187.5 and 312.5 Hz on roll, pitch
  and yaw (bins 32, 24 and 40 at 1 kHz, window 128), FFT_NUM_FRAMES 3.
  FTN2 centre peaks over 106 messages: 248.0, 185.0 and 310.0 Hz. On
  master (the test applied to `b8362e4470`) yaw centres on pitch's
  185.0 Hz and the test fails; with the HAL fixes but the AP_GyroFFT
  change removed (shared window) pitch centres on roll's 248.0 Hz. At FFT_NUM_FRAMES 4 the shared window
  passed (an axis's own tone is in it twice), hence 3.
- `test_dsp_average`: mean of the last 3 frames of 1..8 is 7.0; the old
  update gives 5.0 and both tests fail; a slice counter shared between
  axes fails the second (2.67). At 4 slots a shared counter passed,
  hence 3 (found in review). After the rework the frames' powers are
  squared (mean 49.7, old update 37.7, shared counter 21.3), as with
  frames 1..8 the mean of the last three was also the middle frame.
- GyroFFT, GyroFFTHarmonic, GyroFFTAverage, GyroFFTContinuousAveraging,
  GyroFFTAverageAxes, GyroFFTPostFilter, GyroFFTMotorNoiseCheck pass.
- Every commit builds SITL copter and sitl_periph_PPP AP_Periph; the
  unit test passes from its commit on.
- MatekH743 copter: +424 bytes as opened, +196 after the rework.
- After the rework all eight FFT autotests pass at `6775906a2d` (the
  spectrum branch on it); with `select_axis()` removed from `run_cycle`,
  pitch centres on yaw's tone and GyroFFTAverageAxes fails.

## Review (2026-12-16)

Claude reviewers on the AP_HAL commits, the AP_GyroFFT and test commits,
and the whole diff; Codex cold reads of the AP_HAL and AP_GyroFFT parts.
No must-fix in the code; the findings, all from more than one reader
unless marked:

| Finding | Disposition |
|---|---|
| `fixup!` commit on the branch | Rebuilt without it |
| Commit order: with the off-by-one fix ahead of the per-axis commit, FFT_NUM_FRAMES 2 averaged each axis with the previous one in between | Per-axis AP_GyroFFT commit moved straight after the HAL structure |
| Boot noise reference learnt from a part-full per-axis window, up to 5 dB low | Warm-up is the larger of a window of samples and FFT_NUM_FRAMES frames per axis |
| Memory estimate counted each frame as a whole window, tripled; message described the wrong fallback | Counted at half a window per frame plus the average; message says what happens |
| Frame sized before the memory check could shrink the window (Codex, pre-existing) | Own commit, ahead of the rest |
| Lag change not stated | Parameter doc and message |
| Self-test did not select its signal | `select_signal(_update_axis)` |
| `set_num_signals()` allocated before freeing; orphaned constructor average; `_signal` not reset | Frees first, resets `_signal` |
| Tune stop allocated the buffer with no tune started (Codex) | Returns first |
| Unit test at 4 slots passes a shared slice counter | 3 slots |
| Off-by-one message misdescribed the mechanism; test message "two commits back"; tune message understated | Reworded |
| Stale DSP.h comments; const accessor returning a mutable pointer | Fixed |
| Warning did not say what to do | "lower FFT_NUM_FRAMES" (47 chars) |
| No guard against MAX_SIGNALS below the axis count | `static_assert` |
| Test setup copied between two tests | `set_gyro_fft_tones()` helper |
| Autotest does not prove averaging happens | Left: the unit test covers the average; the autotest covers the axes kept apart, and says so |
| Pass the signal count to `fft_init()` instead | Declined: changes every HAL backend; one reallocation at init |
| Notch-tune stop races the FFT thread adding a frame (Codex) | Pre-existing, unchanged in kind; now spoils only the tune result |
| Negative FFT_NUM_FRAMES reaches `fft_init` as 255 (pre-existing) | Separate change |
| Out-of-range FFT_MINHZ can wrap the bin range (Codex, pre-existing) | Separate change |

### Audit of the fixes (Codex, 2026-12-16)

21 of 22 CLOSED; the per-axis commit's message did not say the memory
check can cut the window or turn the FFT off (PARTIAL). New in the
changed lines, all fixed: the autotest's peak check, rewritten as
`abs(...) > bin_hz` on a review nit, passed a NaN peak (back to
`not ... <=`, commented); the unit test's comment said 3 slots were
"not a multiple or factor" of 3 signals, when being equal is the point;
the lag advice missed that FFT_NUM_FRAMES 2 averaged nothing before;
the test's message described the shared window after the fix, not
master. Declined: the estimate is 108 bytes low at 8 frames (window/2
against window/2+1 floats); the explicit reboot at the end of the test
(the playbook asks for it after a Copter flight); the self-test leaves
its last tone in roll's window for N roll frames after a pre-arm
self-test, as it did in the shared window (pre-existing in kind).

### Cold read of the rework (Codex, 2026-12-16)

No defect in the per-axis code. Fixed: the frame-size example could
not happen with stock limits (now an F7 at 256 cut to 32); the per-axis
message claimed the full mean a commit before the off-by-one fix, and
its "a third of an old value" lag rule was wrong at the low end (now
stated plainly); when the windows could not be allocated the averages
were kept unused, 3 KB at window 512 (now both freed); the unit test's
ramp let a middle-frame answer pass (squared powers); the autotest
passed on one FTN2 record (at least 50). Pre-existing and left: with
averaging on, the notch tune sums into the same buffer, now roll's
average (Andy: notch tune stays out of this PR); the tune-stop race;
the Nyquist bin is never averaged; running-sum rounding; negative
FFT_NUM_FRAMES; SITL's own FFT buffer allocation unchecked; FTN3 energy
from the unaveraged bins; the self-test's last tone in roll's window.

### Self-test with averaging on a 1 kHz gyro (SITL, 2026-12-16)

Found running the static notch applet's SITL test with FFT_NUM_FRAMES
3: the FFT's pre-arm self-test fails and the copter never arms. Master
fails the same way (180 failure messages in 5 s, the same tones, each
about 1 Hz low; FFT_WINDOW_SIZE 512, INS_FAST_SAMPLE 0, FFT_MINHZ 170,
FFT_MAXHZ 450), so it is pre-existing and not this PR's. With averaging
the peak frequency comes from Jain's estimator on the averaged power
rather than Quinn's on the complex bins, `calc_frequency()` truncates it
to whole hertz, and the two together exceed the self-test's 1 Hz
tolerance at 1.95 Hz bins. A numpy model of the self-test agrees on 23
of SITL's 31 failing tones (the rest sit at the truncation boundary) and
passes at 2, 4 and 8 kHz (worst 1.78, 2.56 and 4.12 Hz against 1.95,
3.91 and 7.81). At 2 kHz with FFT_NUM_FRAMES 8 the applet's test passes
on this branch. A fix (no truncation, or a tolerance that allows for
the estimator) would be a separate PR.

The branch is carried, with the Lua spectrum on it, on a 4.7 beta as a
topup (every library file as here; 4.7 needs only its scripting define).
Not flown yet; the planned flight sets FFT_NUM_FRAMES 8 on a 4 kHz gyro.

## Flight (tier 1, 2026-12-17)

One hover, 62 s in ALT_HOLD, on the 4.7 beta topup that carries this
branch (`SmallFastDrone V4.7.4-beta1 (28dfb397)`). Every library file
is as on this branch. The log is log16, STAT_BOOTCNT 537. The vehicle
was a 6-inch 6S quad with a 4 kHz gyro (INS_GYRO_RATE 2), FFT_NUM_FRAMES
3, FFT_WINDOW_SIZE 512 (7.8 Hz bins), FFT_OPTIONS 0 and 20-248 Hz. The
static notch applet had set the FFT up and read its per-axis spectra
through the stacked Lua binding.

- The self-test passed: the copter armed with ARMING_SKIPCHK 0, and a
  failed self-test blocks arming. This agrees with the model above,
  whose worst error at 4 kHz is 2.56 Hz against a 3.91 Hz tolerance.
  The 1 kHz failure is untouched by this flight.
- The averaged peak followed the motors. Over 11-70 s, FTN1.PkAvg had
  a median of 132 Hz (p5-p95 113-144 Hz), against a fundamental of
  132-141 Hz from the four motors' mean ESC RPM. The per-axis SNR
  medians were 26.6, 26.3 and 28.8 dB.
- Nothing followed the FFT in this flight: the harmonic notch was on
  ESC RPM and the static notch was fixed. So the flight exercises the
  average, the self-test and the binding, not a notch fed by the FFT.

## Reproduce

```
git checkout pr-fft-axis-average
./waf configure --board sitl && ./waf copter
./waf --targets tests/test_dsp_average && ./build/sitl/tests/test_dsp_average
Tools/autotest/autotest.py test.Copter.GyroFFTAverageAxes
```

To break it: drop the `select_axis()` call in `AP_GyroFFT::run_cycle()`
and GyroFFTAverageAxes fails; restore the old slice update in
`update_average_from_sliding_window()` and the unit test fails.

## PR body

[PR_BODY.md](PR_BODY.md), as posted.
