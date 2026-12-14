# EKF3/OSD: show flow lockout resets on the OSD, make their messages optional

**Open as [#34630](https://github.com/ArduPilot/ardupilot/pull/34630)**,
opened 2026-10-05 from `andyp1per/pr-osd-ekf-lanes-flow-reset` at
`b993d77c7a`. Head `749bf16701` (pushed 2026-10-05 21:05). Record written
2026-10-05.

Head history the same day: `b993d77c7a` -> `6ed939c51b` (12:59, the
option moved from bit 4 to bit 6 in code, docs, commit message and test,
and the test subject shortened; the four commits from the option onwards
renumbered `2b49d7b3af`, `948e72ad06`, `ca6c02dfa3`, `6ed939c51b`) ->
`749bf16701` (21:05, fast-forward: #34543's second round of display
changes carried across as `89955625d3` + `749bf16701`). Commit hashes in
the sections below are as of `b993d77c7a` unless named otherwise; the
code they describe is unchanged apart from the bit number.

## Stacking

GitHub shows the PR based on master, but it is stacked on two open PRs and
carries their commits (24 in all; only the last eight are its own):

| base PR | branch | head stacked on | record |
|---|---|---|---|
| #33484 single-axis flow lockout recovery | `pr-vel-flow-axis-gate` | `669172801f` | [33484](../33484/) |
| #34543 OSD item per EKF3 lane | `pr-osd-ekf-lanes` | `7c149439c1` | [34543](../34543/) |

Built by checking out `origin/pr-vel-flow-axis-gate` and cherry-picking the
#34543 commits on top, then the eight commits of this PR. Use origin's
#33484 branch, not a local one: on 2026-10-05 the local
`pr-vel-flow-axis-gate` was the unsquashed 15-commit series at `853f3f2177`
while the PR head was the squashed 7 commits plus one.

Two conflicts come up every time the stack is rebuilt, both from the two
PRs each adding a per-axis flow timer:

- #34543's cherry-pick of "AP_NavEKF3: report the status of each lane"
  conflicts with #33484 over `flowFuseTimeAxis_ms`.
- Since `7c149439c1` #34543 calls its own timer `flowPassTimeAxis_ms`.
  Resolve by keeping #33484's `flowFuseTimeAxis_ms` exactly as #33484 has
  it (under `EK3_FEATURE_OPTFLOW_AGL_KF`, also stamped at relative-aiding
  entry and after a reset) and adding `flowPassTimeAxis_ms` beside it,
  written only where an axis passes its innovation check. Check with
  `git diff origin/pr-vel-flow-axis-gate -- libraries/AP_NavEKF3`: only
  lane-status additions should differ.

When either base PR merges, rebase onto master and drop its commits.

## What it does

At `b993d77c7a`, eight commits:

- `108698fe4c` AP_NavEKF, `25a994f29f` AP_NavEKF3: the lane status gains
  `flow_x_reset` / `flow_y_reset`, set after a velocity reset that
  recovered that axis from a lone lockout. The axis is the more stale of the
  two at the reset (`axisLockout` guarantees one stale, one fresh).
- `1527cf8116` AP_OSD: that axis's arrow is not drawn while the flag is set.
- `6eeb42eb08` AP_NavEKF3: the rename above.
- `2b49d7b3af` AP_NavEKF3: `EK3_OPTIONS` bit 6 (`QuietFlowVelResets`)
  stops the per-reset "flow vel reset N (axis lockout)" statustext. Default
  off, so the messages stay on. The pause, deferral and low-quality messages
  are not affected.
- `fb4c8fbfee` AP_NavEKF, `2aecc0febb` AP_NavEKF3: the reset flag is held
  for 250 ms, not 500 ms.
- `b993d77c7a` autotest: a subtest of `EK3_FlowAxisLockoutRecovery`.

## Decisions and why

### The reset statustext is optional, not removed

The operator asked on 2026-10-05 for the messages to be muted, as the OSD
now shows each reset. A mute was written (`9b33a81fc8`, with an autotest
moved to `XKF7.FVC`), reviewed and dropped before the PR opened, because it
contradicts a tier-1 finding: [33484](../33484/README.md) "Proposed fix 2"
made the message per-reset after flight log7, where `XKF7.FVC` reached 3
but only two messages appeared and the missing one was the reset that
mattered. The mute also lost the `MSG` log record, every GCS without the
OSD item (off by default), and the Replay sweep's count, which reads
statustexts because XKF7's format record is lost to a reader desync in the
33484 logs. The operator then chose an option bit instead.

Consequence for the Replay sweep: with bit 6 set, its `'flow vel reset'`
needle matches only "flow vel resets paused", one per burst. Replay with
bit 6 clear.

### 250 ms, not 500 ms

An axis still failing after a reset locks out again 500 ms later
(`FLOW_AXIS_LOCKOUT_MS`) and is reset about one flow sample after that.
With a 500 ms flag the arrow stayed dark through a whole run of resets
(up to five, about 2.5 s, before the pause). 250 ms leaves it lit between
resets. *Derived from the source, not measured on an OSD.* The OSD redraws
at 10 Hz, so 250 ms is two or three frames dark.

## Evidence

SITL only (tier 2), at the heads named:

- `EK3_FlowAxisLockoutRecovery` and `OSDEKFLanes` pass at `c24fa3e925`,
  the pre-squash tip with the same tree as `b993d77c7a`.
- The new subtest sets `EK3_OPTIONS` 8|64, provokes a lockout with
  `SIM_FLOW_OFS_X`, waits for core 0's `XKF7.FVC` to count a reset, and
  checks no "(axis lockout)" statustext arrived. It **fails** with the
  option check replaced by `if (true)`: "flow vel reset announced with the
  quiet option set".
- Built with `EK3_FEATURE_OPTFLOW_AGL_KF=0` and with
  `EK3_FEATURE_OPTFLOW_FUSION=0` (binary checked for the AGL-KF-only
  "flow recovery deferred" string: absent).
- Repeated-lockout reset times at `29e8456bf5`: 35.2 39.0 43.2 47.1 51.2
  56.2 59.2 63.0 67.1 71.1 83.1 87.1 91.0 95.0 99.6 s (5 s then 12 s
  pauses, against minimums of 5 and 10).

Not flown. The OSD display changes from 2026-10-05 (arrow marker, `---`,
alternating tilt arrows) were flown on #34543; the reset flash and the
option have not been.

## Review findings (2026-10-05, /pr-review: four Claude readers, Codex)

Fixed before opening:

- Mute contradicts the 33484 record - reverted, option bit instead.
- Both axes shown fused for 500 ms on relative-aiding entry and after a
  reset, with nothing fusing (Claude whole-diff and Codex, independently).
  Caused by the first stack resolution sharing #33484's timer. Fixed by the
  rename. Also removed the duplicate-member build break whichever base PR
  merged second.
- Back-to-back resets read as one long blackout - 250 ms.
- Codex on the fix round: the quiet check matched "flow vel resets paused",
  which the option deliberately keeps - now matches "(axis lockout)".

Dropped with the mute: the gate-off check made vacuous (XKF7 is only
written with `AglKfForOptflow` set), and the reset waits not filtering
XKF7 by core.

Accepted as open:

- No test reads the flash off the OSD. `OSDEKFLanes` runs on the ground
  and a reset needs `takeOffDetected` and AID_RELATIVE.
- `flowPassTimeAxis_ms` comment "written nowhere else" ignores its init;
  wording only.

## Replay

No estimator change: the lane status is output-only and the option gates
a statustext. Nothing to replay; recorded in [REPLAY_LOGS.md](../REPLAY_LOGS.md).

## 2026-10-16: rebuilt on the current bases, the quality floor added

Pushed `749bf16701` -> `b081354744` (forced). The stack is rebuilt on
#33484 at `edb0cc387e` (the D gate and the latch store ordering) and
#34543 at `023c651ac8` (squashed, plus the AHRS semaphore and the RSSI
style flow signal strength): the ten #34543 commits cherry-picked, then
seven of this PR's eight. Resolutions:

- "AP_NavEKF3: report the status of each lane": #33484's
  `flowFuseTimeAxis_ms` block kept as #33484 has it, #34543's
  `flowPassTimeAxis_ms` added beside it.
- `25a994f29f`: the reset-axis stamp added under #33484's
  `otherAxisPassed` gate; the lane status reads `flowPassTimeAxis_ms`.
- `1527cf8116`: #34543's parameter text, with "going out once when a
  velocity reset recovers it" added.
- `6eeb42eb08` (the timer rename) skipped: the first resolution already
  makes that split.
- `89955625d3`, `749bf16701` not carried: #34543's squash holds them.

Checked against the old head: AP_NavEKF3 differs only by #33484's own
changes since `669172801f`; AP_AHRS, AP_NavEKF and AP_OSD only by
master's and the two new #34543 commits.

New here, unflown: `0fea569c8b` (AP_NavEKF) and `935a53cde6`
(AP_NavEKF3) put `EK3_FLOW_QMIN` in the lane status; `8fafff1900`
(AP_OSD) shows it as 50 on the signal strength, flashing below it, 0-99
over 0-255 with no floor; `b081354744` an `OSDEKFLanes` subtest. Why 50:
on Q25v1 indoors `OF.Qual` sat at median 58 against QMIN 60, which a
scale from QMIN to 255 would show as 0-3.

`OSDEKFLanes` passes (QMIN 51 a steady `50`, 102 `25` flashing, 0 back
to `20`, SITL quality 51); `EK3_FlowAxisLockoutRecovery` passes, all ten
subtests including the quiet option and "Both axes wrong". Title now
"AP_NavEKF3: show flow resets and the quality floor on the OSD, make
reset messages optional"; description updated.

## 2026-10-30: the quiet option and the reset flag flown; rebuilt on #33484's squash

Three lockout resets counted in `XKF7.FVC` with `EK3_OPTIONS` bit 6 set and
no "(axis lockout)" message: SFD-O4 log57 core 1 at 941.4 s (`6d754361`) and
the Q25 runaway at 122.4 and 124.0 s (`308a7e73`). Both vehicles fly an MSP
DisplayPort OSD (`OSD_TYPE` 5) with the lane items on (`OSD1_EKF0_EN`, and
`OSD1_EKF1_EN` on SFD-O4), and the Q25 sets `EK3_FLOW_QMIN` 60, so the lane
reset flag, the flash and the quality floor all ran; what the OSD drew is
not in the log, so the display is still unconfirmed. Nothing to squash: none
of this PR's own commits had flown, so none is a fix on a flown commit.

Rebuilt on #33484's squash: `b081354744` -> `d402ac272a`, the 21 commits
after `edb0cc387e` cherry-picked onto `e0e4a38f57`, empty diff against the
old head. #34543 has since been rebased onto newer master (`17f017fb8c`);
the copies here are left as they were. The mechanical gate reports three
older commits whose bodies carry squashed subjects (`e5ac04130f`,
`a488b89db8`, `60b8bd1d79`), unchanged by this rebuild.

## 2026-10-30: lockouts counted in flight, SFD-O4 log65

log65 (3408138/646), beta `52b1d36f`, `EK3_OPTIONS 94` (bit 6 set): three
lockout resets on core 1 (`XKF7.FVC` 0 -> 3 at 63.6, 83.2 and 132.5 s,
FVU never set) and no reset statustext, as bit 6 intends. Each reset is in
`../33484/` (2026-10-30). The OSD (`OSD_TYPE 5`, `OSD1_EKF0/1_EN`) drew
every frame; what it showed is not in the log and no pilot report was
taken.

A limit seen on log61 (3408138/639): core 1 was 13 m/s and 300 m wrong
while its status said healthy (`XKF4.SS` unchanged, SV and SP 0), so a lane
item had nothing to flag. Lane status reports what is being fused, not
whether the result is right.

## 2026-10-30: the quality floor shown only with the AGL KF option

AP-Review at `d402ac272a`, should-fix: `getLaneStatus` reported
`EK3_FLOW_QMIN` whenever the lane was configured for flow, so with
`EK3_OPTIONS` bit 3 clear the OSD rescaled the signal strength to read 50
at a floor that did nothing. Verified: the only code that acts on the floor
is the lockout block in `FuseOptFlow`, under `EK3_FEATURE_OPTFLOW_AGL_KF`
and `option_is_enabled(AglKfForOptflow)`. It is the only writer of
`flowVelResetUnhealthy`; the release run in `writeOptFlowMeas` and the two
readers in Control.cpp act only on that latch. `OSDEKFLanes` set QMIN with
`EK3_OPTIONS` 0 and passed.

Seven commits on `d402ac272a`, unflown; the first three:

- `17ead03a5e` AP_NavEKF3: the floor is copied into the lane status only
  inside the AGL KF block and with the option set; otherwise 0, which the
  OSD already treats as no floor (0-99 over 0-255, no flash), as for
  QMIN 0.
- `a7ac51780b` AP_OSD: the three `OSDn_EKFm_EN` descriptions say the
  floor needs bit 3. Documentation only.
- `057ca0f7d8` autotest: `OSDEKFLanes` first checks QMIN 51 with bit 3
  clear reads 20 on every screen for 2 s, then sets `EK3_OPTIONS` 8 for
  the existing 50 / 25-flashing / 20 checks.

A/B: head binary `d326dc50` fails the new check, 21 of 25 screens reading
`\x0150` after QMIN 51 (the first four still 20); fixed binary `767152bd`
passes, the trace reading 20, then 50 with bit 3, 25 flashing at 102 and
20 at 0. The CST and Betaflight subtests after it pass with bit 3 left
set. Built: copter, replay and `tool/AP_DAL_Standalone` as CI configures
them, and copter with `EK3_FEATURE_OPTFLOW_AGL_KF=0` and with
`EK3_FEATURE_OPTFLOW_FUSION=0`. Output-only: nothing logged or replayed
changes.

Follow-up from the quick review's cold read of `17ead03a5e`, verified:
`EK3_OPTIONS` can change in flight, and only the setting of
`flowVelResetUnhealthy` tests the option. Its release (against
`_flowQualMin`), its disarm clear and both places it blocks flow aiding do
not, so with bit 3 cleared after a latch the floor stayed in force while
the lane reported 0. `7e63c513bf` (AP_NavEKF3) also reports the floor
while the latch is set; the latch itself is untouched. `191ad8c36b`
(autotest) adds an `OSDEKFLanes` leg: take off in ALT_HOLD with QMIN 40,
quality 10 and `SIM_FLOW_OFS_X` 1, wait for lane 1's "flow quality 10 too
low", clear bit 3, raise the quality to 20 (below the floor and the 44
release) and wait for `\x0125` flashing. The quality step is a marker:
MSP is not read through the flight, so 23 s of earlier screens are queued
ahead (a first version read only those, 232 screens of 12 flashing, and
passed on both binaries). A/B: option-only binary `bc578353` fails, lane 1
reading "C1 ---" with a steady 7 for 60 s; fixed `db4019ef` passes, "C1
---" with 25 flashing, twice, and again at the committed head
(`3de3eec4`). Copter, replay and `tool/AP_DAL_Standalone` build.

Round 2 of the cold reads. `wait_osd_ekf_lane(flashing=True)` passed on
one screen with the text and one without in a 2 s sample, so the queued
pre-change screens would have let a steady 25 pass. `9a64b9bc5f` applies
#34543's `af50a66828` logic to this PR's copy in arducopter.py (screens
from the first match on, the text must go and come back); offline, the
old predicate passes queued-then-steady and the new one does not.
OSDEKFLanes passes at head (`93ef49e8`), all four flashing waits
included, and the option-only binary `bc578353` still fails the latch
leg, "never showed b'\x0125' flashing" with lane 1 a steady 7.
`6b84dcfeb9` (AP_OSD) words the descriptions for the latched case.
Not changed, noted: the latch releases at QMIN + 10%
(Measurements.cpp:185), so with quality between QMIN and that the
strength reads above 50, unflashing, while the lane stays latched. That
was so with bit 3 on before this round, and the lane reads "C1 ---"
while latched.

No change on the flown vehicles: the Q25 sets QMIN 60 and logged lockout
resets, which run only with bit 3, so its display is as before. Derived
from the source, not from its parameter dump.

The minor on `ResetVelocityToFlow`'s covariance is left: the function is
#33484's (`020cdcdced`), not this PR's. Doing it properly means a 2x24
Jacobian of the solved N/E velocity in the quaternion and vel-D states,
setting `P[4..5][k] = J P[:,k]` and `P[4..5][4..5] = J P J^T + R`, then a
SITL A/B and a replay; at least the yaw term would add `vE^2`, `vN^2` and
`-vN vE` times the yaw variance.

The PR description is stale on the floor, the commit count and the
`OSDEKFLanes` sentence; a draft update is in the scratch dir.

Pushed 2026-10-30 to andyp1per with a lease on the old head: `d402ac272a`
-> `9a64b9bc5f`.

## 2026-10-31: the stale-range deferral flown, SFD-O4 log70

SFD refresh12 topup3, firmware `ea8cef60` (the flight card commit, same code as `f93bd10a`). "EKF3 IMU1 flow recovery deferred, range stale" came at 228.24 s, in
acro on the flow lane, with core 1 6-7 m/s above GPS and the range finder
returning no data. No reset followed, and once the range came back at 230 s
core 1 converged to GPS within 2 s. Replay matches the log. No lockout
reset fired in logs 66-71 (no "flow vel reset" message). Bench check 0d,
the OSD floor, left no log, and `EK3_FLOW_QMIN` was still 60 afterwards.

### Superseded 2026-10-31 by the squash audit

"No lockout reset fired in logs 66-71" above is wrong. `EK3_OPTIONS 94`
sets bit 6, which quiets the reset messages, and `XKF7.FVC` counts three
resets on core 1: log68 at 77.57 s, log69 at 181.27 s and log70 at 287.57 s.
The no-reset account of the 228.24 s deferral still holds
(`squash-audit-2026-10-31/B.md`).

## 2026-10-31: description and replies posted

Description replaced with the 10-30 draft plus the flight line (bit 6: six in-flight resets counted in XKF7.FVC with no statustext). The original body is kept in that session's scratchpad only; the PR history shows it.

## 2026-10-31: squashed after the flight audit

Pushed `9a64b9bc5f` -> `c63cdfafdd` (force, 37 commits to 33, same tree; backup `pre-squash/34630-1031`). What folded and what stays on top, and why: `squash-audit-2026-10-31/squash_B.md`.

## 2026-11-02: AP-Review at the squashed head

REQUEST CHANGES at `c63cdfafdd` (round 5). Blocking: OSDEKFLanes' no-flow flash check fails 2 of 4 runs with CI's terrain tile, as the rangefinder reads about 0.55 m on the ground, flow goes invalid and the lane turns from `C1 REL` to a flashing `C1 ---` before REL can flash (the tests2b failure at `9a64b9bc5f`). The bot suggests waiting for the no-data signal strength `b"\x01--"` to flash instead. Should fix: rebase, `arducopter.py` conflicts with master's ScriptingOSDDrawScreen tests, so PR CI was skipped. Minors: reset covariance (owed), flow latch threading (note).

## 2026-11-02: rebased onto master, the no-flow flash flake fixed

`sq/34630-1102` at `af51f5ef62`: the 33 commits (#34533's four, #33484's five, the older nine of #34543, this PR's fifteen) cherry-picked onto master `1d44127b86` with each file's patch identical to `c63cdfafdd`'s, the ScriptingOSDDrawScreen conflict resolved as on #34543, then `af51f5ef62` "autotest: keep SITL terrain out of OSDEKFLanes" on top.

The blocker is the terrain cause #34543 and refresh12 already fixed (351aea9eaa, b8a7a6be2e on refresh12, folded into #34543's 1356f5f0e1) but #34630's older copy of the test never got: SIM_TERRAIN 0. Probe (throwaway test, three runs each way, CI's tile cached): with terrain the range finder reads 54 cm at rest and the flow lane reads REL for 0.78-0.87 s after the flow stops, `---` from 1.35-1.43 s; with SIM_TERRAIN 0 it reads 0 cm, REL for 4.43-4.53 s, `---` from 5.01 s (the EKF's under-0.5 m on-ground flow hold, then the flow fusion timeout). OSDEKFLanes with the tile: 5/6 before, the failure being the bot's "never showed b'C1 REL' flashing" with the lane straight to a flashing `C1 ---`; 10/10 after; ScriptingOSDDrawScreen 1/1. The bot's suggestion of waiting for the `--` signal strength was not taken: it flashes in both states, so the leg would pass without checking that a REL lane flashes when its flow sensor goes quiet.

Codex unavailable (usage limit to 2026-11-04), cold read by Claude: nothing blocking; minors left as they are - the comment does not name the on-ground hold or the 5 s limit (kept identical to #34543's and refresh12's text), and the commit can fold into c12dd4909d at the final squash. Not pushed; no refresh12 commit needed.

## 2026-11-02: pushed

Pushed to `af51f5ef62` (refresh12 `b1093230e6` locks it). Reply posted: https://github.com/ArduPilot/ardupilot/pull/34630#issuecomment-6576456205.

## 2026-11-02 (later): compile-time option and shorter descriptions

Andy's decision on round 6's minors: the EKF lane items get their own compile-time option, off by default upstream and on in SFD, and the EKFn_EN descriptions go to one line. `AP_OSD_EKF_LANES_ENABLED`, defaulted in AP_OSD_config.h to `(CONFIG_HAL_BOARD == HAL_BOARD_SITL)` (as AP_DDS_CLOCK_SUB_ENABLED does) so the OSD lane tests still run in SITL; it guards the three AP_OSD_Setting members, their var_info2 entries (indices 11-13 unchanged), draw_ekf_lane() and its calls. build_options.py lists it as OSD_EKF_LANES (a `Tools:` commit: upstream's checker refuses `scripts:`), and extract_features.py finds it by AP_OSD_Screen::draw_ekf_lane (checked on MatekF405 binaries both ways). The EKF/AHRS lane status (nav_lane_status, getLaneStatus, get_ekf_lane_status) is not guarded: it has no other caller, and with the option off the linker drops it (no such symbol in the MatekF405 off build), so guarding it would put an OSD define into the EKF for no flash (ARCH-3/ARCH-14 weighed). Refresh12 (`r1102b/osd-r12c`: 068b8f1c2d, bf28d1bd82, cbd4b99869, df3a807763) also turns it on for the ten SFD boards next to AP_AHRS_EKF_RESET_ENABLED.

MatekF405 copter (text+data): master base 873700, PR with the option off 873844 (+144), on 874584, so 740 bytes. This PR's OSD additions (quality floor, reset arrows) are all inside draw_ekf_lane, so the same guard covers them. Branch `sq/34630-1102d`: 74ccfe52a6, 98a87fd491, 0294761bb0. Not pushed. Reply drafted on the ResetVelocityToFlow covariance: #33484's code (020cdcdced), whose ACCEPT review at that code raises nothing on it.

### Correction, same day: a cold read of the six commits

The flash figures above understate the cost. MatekF405 includes `minimize_fpv_osd.inc`, which sets AP_OPTICALFLOW_ENABLED 0, so they leave out the flow half of draw_ekf_lane and getLaneStatus's flow branch; "the linker drops it" was also too strong, as the state the lane status reads stays. Remeasured on JHEM_JHEF405 copter (1 MB, analog OSD, optical flow in, `minimize_common.inc` only), with flow symbols confirmed in every build:
- master 915868, option off 918164 (+2296), on 919296: the items cost 1132 bytes. With them off this PR is +2296 over master (+144 on MatekF405, where flow is out), most of it the EKF flow work it carries (#33484's recovery, the quality floor, the quiet reset option).

The earlier note that the quality floor is covered was about the guard only; the shortened descriptions had dropped that the signal strength is scaled so EK3_FLOW_QMIN reads 50 and flashes below it, which is how a user reads the number. Put back in the one line. Also: AP_OpticalFlow include inside the guard, build_options.py depends on `OSD,EKF3`, the description commit counts 955 characters (not 766). Unchanged and now said in the description draft: get_ekf_lane_status() here still gates on active_EKF_type(), as this PR carries the older #34543 copy without c9e766c8cc's DCM fix. Branch `sq/34630-1102e` (supersedes `-1102d`): 3cf3dc8903, 71321f6eb1, 0b2644e19d.

Pushed 2026-11-02 (afternoon) to andyp1per with a lease: `af51f5ef62` -> `0b2644e19d` (refresh12 `df341758a7` locks it). Reply: https://github.com/ArduPilot/ardupilot/pull/34630#issuecomment-6580089230. Description updated.

## 2026-11-02 (night)

AP-Review round 7 (COMMENT at `0b2644e19d`): the EKFn_EN one-liners dropped when the EK3_FLOW_QMIN floor applies. They now say "when it has one (EK3_OPTIONS bit 3)" (`355d45685c`, fast-forward; refresh12 `38acc82154`). The covariance note is accepted as #33484's. Pushed 2026-11-02 at `355d45685c`.

### 2026-11-06: restacked as `r1106/34630-restack` (`b9e7518181`) on #33484's `707e0e621f`, not pushed

All 29 commits identical by range-diff; the tree differs from `3a44baaca3`
only by the comment. The covariance note is answered in #33484's record. A
minor noted for later: XKF7 stops logging when the AGL KF option is cleared
while a latch is still active (AP_NavEKF3_Logging.cpp:240).

Pushed 2026-11-06: `pr-osd-ekf-lanes-flow-reset` `3a44baaca3...b9e7518181` (forced, restack). Reply posted: https://github.com/ArduPilot/ardupilot/pull/34630#issuecomment-6690426917

### 2026-11-07: restacked on #34543's `871498e4aa` as `r1107/34630-restack2` (`11985e483f`), not pushed

AP-Review at `b9e7518181` (COMMENT), should-fix: during a DCM fallback the lane items go blank, because this PR's copy of #34543 gated `get_ekf_lane_status()` on the active EKF. Rebuilt from #33484's `707e0e621f`. First come #34543's 15 commits, unchanged (range-diff 14 `=`; the one `!` is #33484's context around `flowPassTimeAxis_ms`; the -U0 changed lines are identical). Then this PR's own 14 commits.

- Dropped: the copies of #34543's guard, shorten and build-option commits; `6ce4673ffb` (SIM_TERRAIN 0, now in #34543's test commit); `f00272b60a` and `b9e7518181`, both empty in the one-line descriptions.
- The description edits moved into the one-line form: the floor clause into "show the flow signal strength against the lane's quality floor", the bit 3 clause into "say the EKF lane quality floor needs EK3_OPTIONS bit 3".
- The tree differs from `b9e7518181` only by #34543's `c9e766c8cc` (configured EKF3 and started) and `faaf49b10d` (`Rover.OSDEKFLanesDCMFallback`, the MSP helpers moved to vehicle_test_suite.py).
- At the head, `OSDEKFLanes`, `EK3_FlowAxisLockoutRecovery` and `Rover.OSDEKFLanesDCMFallback` pass. With the gate put back to `active_EKF_type()`, the Rover test fails: row 9 is blank through the fallback, "never showed b'C0 CST' flashing".
- Copter builds at every commit. The covariance and latch-threading notes are unchanged.
- No SFD port: the beta already carries #34543 at `871498e4aa`.

Pushed 2026-11-07: `pr-osd-ekf-lanes-flow-reset` `b9e7518181...11985e483f` (forced, restack). Description updated (fourteen commits, the stale DCM paragraph removed). Reply posted: https://github.com/ArduPilot/ardupilot/pull/34630#issuecomment-6706615090

## 2026-11-07: the stale-range deferral flown again, SFD-O4 log84 (tier 1)

The SFD beta (refresh13 topup1, build reporting `ea9c6ab5`) carries this
PR at `b9e7518181`, whose tree differs from the head `11985e483f` only by
#34543's commits, which the beta carries at `871498e4aa`. SFD-O4 log84
(3408138/693), `EK3_OPTIONS` 94, `EK3_FLOW_QMIN` 40: 211 s of ACRO with
core 1 on flow, mostly above the 15 m range finder. No lockout reset on
either core (XKF7.FVC and FVU 0 throughout; the count does not depend on
bit 6's announcement). Two "EKF3 IMU1 flow recovery deferred, range
stale", at 303.58 s and 324.31 s, each with the range finder out of range
and core 1 2.6-3.2 m/s above GPS in the second before. The range finder
was back within about a second each time, and a second later core 1 read
0.6 m/s from GPS with no reset. log70 (2026-10-31) had one deferral, with
core 1 6-7 m/s high, converging within 2 s.

Logs 87-88 (2026-11-07, same build, SFD-O4 3408138/699 and /701): three
more "flow recovery deferred, range stale" (log87 at 290.9 s, at the
touchdown; log88 at 101.1 and 133.0 s), none followed by a reset, and
XKF7.FVC 0 on both cores through 96 s and 163 s of ACRO with the flow
lane primary.

## 2026-11-11: restacked on #33484's AGL KF restart confirmation

#33484 gained two commits (a lockout reset waits for range samples to
confirm a restarted AGL KF, and its test) and its base moved to a newer
master, where `SIM_FLOW_OFS` had landed through #34533. The 29 commits of
this PR were cherry-picked onto `799fb45623` cleanly, every patch the same
(one with new context lines only). Copter, plane, rover and Replay build;
`EK3_FlowAxisLockoutRecovery` (with the new "range restarted" leg),
`OSDEKFLanes` and `OSDEKFLanesDCMFallback` pass. Pushed as `e4ae3e3f39`
over `11985e483f`.

## 2026-11-11: restacked on #33484's held-reading fix (`r1111/34630-rdt5` at `1ec664a625`)

AP-Review (COMMENT at `e4ae3e3f39`) raised #33484's held-reading
should-fix here too. The 29 commits are cherry-picked onto #33484's
`b135aa93fd`, and the tree is the old #34630 plus #33484's four new
commits (the RRNJ reading time) exactly. EK3_FlowAxisLockoutRecovery,
OSDEKFLanes and Copter.Replay pass. The push is forced.

## 2026-11-14: rebased onto master for CI, pushed `533725d5e3`

master's `26d668865e` (avoid including AP_InertialSensor.h in the AHRS
headers) moved `AP_AHRS::get_accel()` into AP_AHRS.cpp beside
`get_ekf_lane_status()`, so the PR conflicted with master and CI skipped
every workflow (AP-Review's should-fix on #35147). Replayed onto master
`98f6b8395a` by cherry-pick with both functions kept; `git range-diff`
shows only context changes, in the two AP_AHRS commits and the OSD test
registration. #33484's commits carried here moved with it, unchanged.
Copter builds; OSDEKFLanes and EK3_FlowAxisLockoutRecovery pass (tier
2). Pushed 2026-11-14, force `1ec664a625...533725d5e3`; mergeable again.
#33484's own branch is unchanged and was already mergeable.

## 2026-11-18: rebased onto master with #35077, pushed `d1b0dab77a`

With #33484 (its record): master `ad3f9dd6c3`, force-pushed
`533725d5e3...d1b0dab77a`, 2026-11-18 09:40Z. `git range-diff`: 41 of
43 identical, the two changed being #33484's recovery commit and test,
in context only (#35077's lines). No code of this PR changed.

AP-Review round 15 at `d1b0dab77a`, COMMENT, nothing blocking. It
checked the option-off builds (`EK3_FEATURE_OPTFLOW_AGL_KF`,
`AP_RANGEFINDER_ENABLED`) link. One new minor, in #33484's code (see
that record): after a dip below FLOW_ALT_MIN the stale axis timers let
the first one-axis failure reset the velocity without the 500 ms
persistence. Still open: the range freshness check (minor), the reset
covariance and the flow latch threading (notes).

## 2026-11-19: restacked on #33484's FLOW_ALT_MIN fix, local `sq/34630-1119` (`f7be321b60`), pushed 2026-11-19

The 29 commits of its own cherry-picked onto #33484's `8316113fbb` with
no conflict, all `=` in `git range-diff`, same patch-id as `d1b0dab77a`'s.
Round 15's new minor is #33484's and fixed there. OSDEKFLanes and Rover
OSDEKFLanesDCMFallback pass at #35147's head, which carries this.

## 2026-11-19 (later): restacked onto master with #35105, pushed `746f2908cb`

With #35147's restack (that record): cherry-picked onto master
`321896137f`, every commit `=` in `git range-diff`; force-pushed
`f7be321b60...746f2908cb`. The stack's tests pass at #35147's head and at #33484's
own (tier 2). Nothing of this PR changed.

## 2026-11-20: restacked on #33484's round-19 fixes, pushed `4f1220b5f5`

The bot's two open items were #33484's code and are fixed there. This PR
replays cleanly onto them. Replied (issuecomment-7051120727).

## 2026-11-23: restacked on #33484's test fix, pushed `b450f1a400`

Every commit `=` in `git range-diff`. The tree differs from `4f1220b5f5`
only by #33484's 7-line autotest change (`255fe24724`), so nothing of this
PR changed. CI on this head had not finished when this was written.

## 2026-11-23 (later): the 4 Hz limit documented, pushed `59e895f182`

AP-Review's round 19 at `b450f1a400` reproduced the slow-flow finding in
SITL with `SIM_FLOW_RATE` 3. A gap over 250 ms restarts both axis timers, so
a source slower than 4 Hz never declares a lockout, as without #33484. One
comment-only commit documents that, and this PR's own commits are now
fifteen. Its description, saying the same, was posted the same day.
EK3_FlowAxisLockoutRecovery passes 3 of 3 at #35312's `81e38e253b`, which
carries this commit (tier 2). CI and AP-Review on this head had not finished when this was written.

## 2026-11-24: AP-Review at `59e895f182`, ACCEPT

The 4 Hz comment settles the slow-source minor. Two notes remain, reset
covariance and the flow latch threading, both information only.

## 2026-11-27: restacked on #33484 rebased onto master

#33484 was rebased onto master after #34941 merged (see
`../33484/README.md`). This PR's 30 commits above it picked with no
conflict. The PR's net added and removed lines match the old head's, file
by file. Copter builds; the tests run at #35312's head pass (see #33484).
Pushed `59e895f182` -> `c2b2e05146` (force).

## 2026-12-07: restacked on #33484's squash, pushed

#33484's dip and spell restarts, flown on SFD-O4 log114, were folded into
its recovery commit (see `../33484/README.md`). This PR's 30 commits
picked onto it with each patch unchanged, and the tree is identical to the
old head's. Backup `pre-squash/34630-1205`. Pushed `976953077b` ->
`550cdfac6c` (force).

## 2026-12-08: rebased onto master after #35524 merged

rmackay9's #35524 (merged 2026-12-08) puts a `// log XKn:` comment above
every EKF3 log function (`f727d34a16`), where #33484 adds `Log_Write_XKF7`,
and appends two tests where the flow stack registers its own. This PR
carries #33484's commits, so it meets the same conflicts and was restacked
on #33484's resolved head. Conflicts in AP_NavEKF3_Logging.cpp,
AP_NavEKF3_core.h and arducopter.py; the C++ by hand: XKF7's function and
declaration come before master's XKQ and XKFS comments, with a `// log
XKF7:` comment of their own, and `Log_Write_XKF7` is called beside
`Log_Write_XKF5`, outside #35524's gate, so it is still written for every
core. Onto master `9eebb3a8b2`, 49 commits; range-diff shows only context
and the XKF7 comments. SITL (tier 2): Copter and Replay build,
single-precision Replay and AP_DAL_Standalone at the stack top; at #35312's
head EK3_FlowAxisLockoutRecovery, EK3_FlowVelocityAtAidingStart,
OSDEKFLanes, EK3_PerCoreLogging, EK3_PerCoreLoggingGated and Rover's
OSDEKFLanesDCMFallback pass. Pushed `550cdfac6c` -> `c34aebb479` (force).
Record of the sweep: `Tools/SFD/PR_STATUS.md` in the SFD beta, "2026-12-08
(evening)".

## 2026-12-10: #35599 merged; its two SIM_FLOW_QUAL commits drop out

rmackay9's #35599 (merged 2026-12-09) took #33484's two SIM_FLOW_QUAL
commits (SITL and AP_OpticalFlow), patch-identical, with his
OpticalFlowQuality test. Restacked onto master `e14e58d0f3` with no
conflict; the two commits drop by patch-id, 49 -> 47 commits, and the tree
equals master merged with the old head. SITL (tier 2): at #35312's head
OpticalFlowQuality, EK3_FlowAxisLockoutRecovery,
EK3_FlowVelocityAtAidingStart and OSDEKFLanes pass. Pushed `c34aebb479` ->
`5a24d2cebb` (force). Record of the pass: `Tools/SFD/PR_STATUS.md` in the
SFD beta, "2026-12-10".
