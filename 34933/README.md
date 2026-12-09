# 34933 - AP_NavEKF3: keep the covariance consistent for states flow leaves out

PR: https://github.com/ArduPilot/ardupilot/pull/34933 (branch `pr-ekf3-flow-mask-covariance`), fixes issue #34932.

#33498 leaves the Z gyro bias out of the optical flow Kalman gain while no
yaw is fused, but kept the short-form covariance update, which is only right
for the optimal gain: the masked state's cross-covariances get half their
correction. On the flight that found it (REPLAY_LOGS.md: Q25 hand launch,
`5b70a271`, 2818322/36) the first flow fusion, 3 cm above the hand, left P
indefinite, and `FinishFusion()` then refused updates without raising a
fault. This PR gives each masked state's row of KHP its column: the Joseph
form for the gain actually applied.

Earlier validation (2026-10-29) is in REPLAY_LOGS.md; this directory starts
with the replay below.

## 2026-12-09: Replay either side of #33498, for a test that fails before and passes after

On 2026-12-09, after the dev call, peterbarker asked on the PR for an
autotest that fails before and passes after, and passes before #33498 too. SITL has not
reproduced the break (#34932): it needs the Z gyro bias variance still near
its initial value (armed within seconds of the EKF starting, before the
static yaw fusion shrinks it), an unaided velocity correlated with yaw (the
copter carried in the hand) and a very precise first flow sample. So the
flight that found it was replayed through master either side of #33498 and
through this PR. The log is not public; the method and the numbers are.

| Replay of the same log | P after the first flow fusion (11.114 s) | refused updates to disarm at 35.7 s (to end of log) | Z gyro bias in flight, 10.9-33.2 s |
|---|---|---|---|
| master before #33498, `3e5edb9d5a` | positive definite throughout | 0 (0) | -1.23 to +1.49 deg/s, learned from flow |
| master with #33498, `2ddafaf0ed` | indefinite for 3086 of the 3090 updates that follow | 661 (2472); to disarm 275 `FuseVelPosNED`, 250 `FuseOptFlow`, 136 `fuseEulerYaw` | 0 |
| this PR's base, `6743a33579` | identical to the row above, sample for sample | 661 (2472) | 0 |
| this PR, `47d399e569` | positive definite throughout | 0 (0) | -0.01 to +0.11 deg/s |

![Refused updates and Z gyro bias, three Replay builds](plots/replay_2026-12-09.png)

- It passes before #33498, fails from #33498 on, and passes with the fix,
  which keeps what #33498 is for: no Z gyro bias learned from flow without a
  yaw reference. The regression is #33498's mask; `FinishFusion()` (May
  2026) only gathered the symmetrised update the fusions already used.
- On master the visible damage is smaller than on the beta that flew: the
  maximum height variance in flight is 3.41 m^2 with #33498 against 0.84
  before it and 0.80 with the fix, and the replayed climb at 29-32 s is
  +0.20 m/s in every build against the baro's +0.30. The flown vertical
  runaway came from the beta's other height paths.
- Every build, before and after, has 6 indefinite results at 6.9 s before
  launch, with pivots of -7e-12 to -6e-13 on the correlation scale:
  rounding, not this defect.
- From the crash at 33.2 s the builds are not comparable: the vehicle
  tumbled, lay inverted and was handled, and every build's gyro biases leave
  the truth there (this PR ends at -0.57 deg/s Z; the raw gyro read 0.00
  deg/s at rest before flight). The figure shades that span.
- rmackay9's review asked for `uint16_t` loop indices in place of
  `unsigned`; folded into the PR's one commit as `3607ed983c`. Its
  instrumented replay is identical to `47d399e569`'s: the same refusal CSV
  and the same replayed XKF1, XKV1 and XKV2.

### Method

`replay-2026-12-09/`:

- `instrument.py WORKTREE` tags each `FinishFusion()` call with its caller
  and writes a CSV row per call: the IMU sample time, the core, whether it
  was refused and on which state, and whether P is positive definite
  afterwards (LDL^T of the correlation matrix, so the test is scale-free).
  It reads only: an instrumented and a plain build of `2ddafaf0ed` replay
  XKF1, XKV1 and XKV2 identically on the replayed core.
- `clean_bin.py IN OUT` drops the replayed XKF4 and XKFA records from a
  Replay output. Replay reuses the source log's FMT records, and the beta
  that flew this log wrote XKF4 and XKFA longer than master (45 and 42 bytes
  against 44 and 29), so a reader loses step after each and skips the
  replayed XKF1 that follows; REPLAY_LOGS.md recorded that the master
  replay's XKF1 did not parse. With them dropped it does.
- `analyze.py [LABEL...]` summarises each run; `--identical A B` compares
  the replayed cores (C >= 100) of two runs. `plot.py` draws the figure.
  Both expect `logs/q25-5b70.bin` and `run/<label>/{ff.csv,clean.BIN}`
  beside them.

Each build: `git checkout <commit>`, `python3 instrument.py .`,
`./waf configure --board sitl --debug --disable-scripting`, `./waf replay`,
then `FF_CSV=ff.csv build/sitl/tool/Replay <log>` in an empty `run/<label>/`
and `clean_bin.py run/<label>/logs/00000001.BIN run/<label>/clean.BIN`. The
log's own parameters are used throughout; `EK3_OPTIONS` 92 means the same at
all four commits (bits 2 and 3; bits 4 and 6 are undefined on master).

## 2026-12-09: SITL logs anyone can replay, with and without the fix

SITL does break P the same way, only too little for `FinishFusion()` to
refuse anything, which is why no autotest has shown the hand-launch failure.
Four flights of master's own tests on `3607ed983c` with `--replay`, each
replayed through `3607ed983c` and through its base `6743a33579`, both Replay
builds configured as the flown SITL binary (`./waf configure --board sitl`),
judged by `Tools/Replay/check_replay.py`, and replayed again through the
`instrument.py` builds to count, from 6 s, the updates that leave P
indefinite:

| SITL flight (`data/sitl-2026-12-09/`) | updates from 6 s (flow) | check_replay: this PR / base | P indefinite: this PR / base | worst pivot: this PR / base |
|---|---|---|---|---|
| `OpticalFlowLimits`, flow with compass yaw (master's Replay test flies it) | 9968 (3096) | match / match | 0 / 0 | -9.7e-16 / -9.7e-16 |
| `FlowGyroZBiasNoYawReference`, no yaw source | 5789 (3664) | match / differ | 0 / 386 | -3.1e-16 / -13.5 |
| `FlowGyroZBiasNoYawReference`, compass lost | 5700 (3640) | match / differ | 0 / 701 | +4.3e-11 / -15.7 |
| `FlowGyroZBiasNoYawReference`, GPS yaw lost | 5428 (3518) | differ / differ | 0 / 255 | -1.6e-15 / -27.8 |

- With compass yaw the replayed EKF is bit-identical with and without the
  change: nothing else moves. Without a yaw reference the flight is
  reproduced only by this PR, so these logs run the changed code, and the
  base leaves P indefinite for hundreds of updates. No update is refused in
  any of them.
- This record predicted, before measuring, that the X/Y accel bias axes
  `dvelBiasAxisInhibit` holds out of the flow gain would make even a compass
  flight differ. `OpticalFlowLimits` shows it does not.
- The GPS-yaw-lost log does not replay exactly through either build (the
  last digits of XKQ differ; no dropped blocks), so its check_replay result
  says nothing either way; its P counts stand.
- Every flight also has 9-21 indefinite results while booting, identical
  with and without the fix, after yaw, position/height and declination
  fusion: the `FuseVelPosNED()` short-form pattern #34932 mentions, not this
  PR.
- `test.Copter.Replay` itself, run on `3607ed983c`, passes all six of its
  configurations (the harness deletes those logs, so `OpticalFlowLimits` was
  flown again on its own for the table).

To repeat: in a tree at `3607ed983c` built with `./waf configure --board
sitl && ./waf copter`, add `LOG_DARM_RATEMAX` 0, `LOG_FILE_RATEMAX` 0 and
`LOG_FILE_BUFSIZE` 32767 to the start of the test (so no block drops), run
`Tools/autotest/autotest.py --replay test.Copter.FlowGyroZBiasNoYawReference`
and copy `logs/` before the next test wipes it. Build `tool/Replay` at
`3607ed983c` and `6743a33579` with the same configure, plain and after
`instrument.py`, as `Replay-fix`, `Replay-base`, `Replay-fix-instr` and
`Replay-base-instr`, then `replay-2026-12-09/judge_sitl.py TREE BINDIR
data/sitl-2026-12-09/*.BIN.gz`.
