# RC_Channel: an aux function to select the EKF primary core

**Open as [#35366](https://github.com/ArduPilot/ardupilot/pull/35366)**,
opened 2026-11-24 from `pr-ekf-primary-aux` at `f47655a6df`, on master
`68b1a73ef2`. Asked for on #34456 by rishabsingh3003: an RC switch for
lane selection as its own aux function, with #34456 cut to refusing a
source set selection under `EK3_SRC_OPTIONS` bit 3.

## What it does

`RCx_OPTION` 188 (EKF Primary Core) sets `EK3_PRIMARY` with
`set_and_notify()`, for this boot only: low, middle and high select cores
0, 1 and 2. Disarmed the primary moves at once; armed it needs
`EK3_OPTIONS` bit 1, as a change to `EK3_PRIMARY` does. Refusals say why:
the EKF for a core that is not running or a change while armed without
bit 1, AHRS when EKF3 is not the configured estimator. AHRS passes the
live armed state (`hal.util->get_soft_armed()`), as the DAL holds it only
as of the last EKF update. Before the cores start a core `EK3_IMU_MASK`
names is taken; the DAL has not counted the IMUs then, and a core whose
IMU is missing falls back to 0, as `EK3_PRIMARY` does. Compiled out
without EKF3 (`AP_AHRS_NAVEKF3_ENABLED`).

Commits: `9a9d475d68` AP_NavEKF3, `f566f96e37` AP_AHRS, `0991d8ee4f`
RC_Channel, `f47655a6df` autotest.

## Evidence

- SITL, tier 2: `EKF3PrimaryCoreSwitch` passes 3 of 3 at the head. With
  the armed refusal removed it fails at the armed leg.
- Replay of the test's log (LOG_REPLAY on): the four primary core changes
  replay; of 312 XKF4 rows at matching times two differ, one at each of
  two changes, where Replay already shows the new core. A parameter
  changed in flight is applied by Replay up to one EKF update early.
- Flash against master `68b1a73ef2`: +392 bytes MatekF405, +440
  Pixhawk1-1M. Builds with `HAL_NAVEKF3_AVAILABLE` 0, and Plane and Rover
  build.

## Review before opening

Mechanical gate clean. Codex cold reads of each commit and of the whole
diff over four rounds. Taken: the pre-start core count, an explicit
`EK3_IMU_MASK` in the test, a test leg for another estimator, the
`AP_AHRS_NAVEKF3_ENABLED` guard, an index the EKF refuses for a switch
position that matches no case, and the live armed state. Declined:
- A build without GCS logs no parameter change, so Replay cannot follow
  this or any other parameter changed in flight there.
- A call through Lua's `rc:run_aux_function()` writes the parameter on
  the scripting thread, as every aux function and Lua's `param:set()`
  already do.
- AHRS's configured estimator is cached for one AHRS update.
- Each successful selection is announced; an RC switch selects only on a
  change, as `EKF_SOURCE_SET` does.

Note: `Tools/scripts/size_compare_branches.py` without
`--parallel-copies` checks branches out in the current directory and
deletes its `build/`; run it in a scratch worktree.

## 2026-11-27: rebased onto master after #34456 merged

Merged #34456 (2026-11-26) adds EKF3SRCPerCoreSelection at the place this
PR adds EKF3PrimaryCoreSwitch, which git split into alternating hunks.
Both kept whole, master's first, each identical to its source;
registration union. The PR's net added and removed lines match the old
head's, file by file.

SITL (tier 2): Copter builds; EKF3PrimaryCoreSwitch and
EKF3SRCPerCoreSelection pass. Pushed `626c4fc53d` -> `9dbd5880df` (force).

## 2026-11-30: the switch selects the IMU of the primary core

Pushed `9dbd5880df` -> `864528982c` (force, 2026-11-30 18:17), on the
same master base. The rework was made outside the primary clone, and no
branch there holds it; this entry was written from the commits on
2026-12-05. Commits: `0f95ebacd7` AP_NavEKF3, `a4cb3e4e59` AP_AHRS,
`caf03fca17` RC_Channel, `864528982c` autotest.

- Option 188 is "EKF Primary IMU": low, middle and high prefer as primary
  the core on IMU0, IMU1 and IMU2, the numbering the EKF's messages use.
  `NavEKF3::setPrimaryIMU()` takes the core as the count of
  `EK3_IMU_MASK` bits below the IMU's, as core i runs on the i-th IMU set
  in the mask. With every IMU in the mask, as by default, the positions
  select cores 0, 1 and 2 as before. An IMU the mask leaves out is
  refused ("EKF3 has no core on IMU0"). Before the cores start an IMU
  the mask names is taken; a missing one falls back to core 0, as
  before. Derived from the source, not measured.
- `setPrimaryIMU()` ends the DAL's current frame before
  `set_and_notify()`. That answers the Replay result under "Evidence"
  ("applied by Replay up to one EKF update early"): the PARM was logged
  inside its frame, before the `RFRF` on which Replay runs the frame's
  update. That result stands as measured at `f47655a6df`.
- AHRS's `set_primary_core_for_configured_backend()` is now
  `set_primary_imu_for_configured_backend()`; its refusal reads "EKF
  primary IMU needs EKF3".
- `EKF3PrimaryCoreSwitch` is now `EKF3PrimaryIMUSwitch`: three IMUs with
  `EK3_IMU_MASK` 6, so core and IMU numbers differ, a check that no
  `EK3_PRIMARY` change is logged inside a frame, and Replay of the log
  through `check_replay.py`.

CI at `864528982c`: all 113 checks pass. Its size table (copter, against
its own rebase onto master `455f3e99d5`): +412 bytes MatekF405, +476
Pixhawk1-1M. The +392 / +440 under "Evidence" were taken at `f47655a6df`
against `68b1a73ef2` with `size_compare_branches.py`, a different
measurement. No AI review of this head.

## 2026-12-05: on the SFD beta; the description still says cores

SITL, tier 2, on the SFD 4.7 beta, where the rework went on top of the
11-24 version (refresh5 topup4, tip `d3425c874c`). Its net change is this
head's line for line but for the beta's EKF3 accessor in AP_AHRS and
4.7's `util.build_SITL()` for master's `build_replay()` in the test.

- `EKF3PrimaryIMUSwitch` passes: `EK3_PRIMARY` logged 1, 0, 1, none
  inside a frame; Replay's XKF1-5 and XKFS match on 1242 of 1242 rows.
- With `dal.end_frame()` taken out it fails at the frame check:
  "primary core change logged before the end of the frame: [1, 0, 1]".
- EKF3SRCPerCore, EKF3SRCPerCoreSelection,
  test_EKF3_option_disable_lane_switch and BaroDriftClearedOnSecondaryCore
  pass alongside it.

The PR's title and description still describe the 11-24 version: "select
the EKF primary core", cores 0, 1 and 2, `EKF3PrimaryCoreSwitch`, and the
11-24 flash numbers. The replacement is `pr-description-draft.md`,
drafted 2026-12-05 and not posted.

## 2026-12-07: the title and description posted

The title and description were replaced with `pr-description-draft.md`
on 2026-12-07, at head `864528982c`. The 11-24 text is in GitHub's edit
history; no comment was posted.

## 2026-12-08: flown, the throw quad's log21 (tier 1)

The SFD beta at `f5dcbedb` carries this PR's 11-30 rework as topup4's
commits on top. The throw quad (TBS_LUCID_H7, 3408138/109) flew a GPS
Loiter with RC7 on option 188 and `EK3_OPTIONS` 222 (bit 1 set), and the
switch was moved eight times, twice disarmed and six times in flight.
Every low and middle position printed "EKF primary IMU0" or "EKF primary
IMU1" and `XKF4.PI` followed about 0.2 s after the stick; both highs
printed "EKF3 has no core on IMU2" and left the lane where it was. Each
switch in flight stepped the attitude by the two cores' difference, at
most 1.7 deg; rate errors in the 0.5 s after stayed within those of
flight with no switch, and Loiter's position error did not grow after
any. Replay reproduces the flight to float rounding through all eight
switches (3e-6 deg, 5e-7 m/s), so the `EK3_PRIMARY` change logged after
the end of its frame switches Replay on the vehicle's update (tier 1b).
Nothing on top of the PR to fold; the beta's six commits go at the next
refresh.

## 2026-12-11: flown in the air on SFD-O4, logs 120 and 124 (tier 1)

SFD-O4 (logs 120 and 124, 3408138/776 and 3408138/782) on the SFD beta
at `7cf9f97f` (code `362ecfb687`, the same commits as the 12-08 flight),
RC7 on option 188, `EK3_OPTIONS` 222. Three selections in flight, all on
Loiter: middle at 176.7 s and low at 324.8 s on log120, middle at 101.1 s
on log124. Each printed "EKF primary IMU1" or "EKF primary IMU0" and
`XKF4.PI` followed; low at boot printed "EKF primary IMU0". High was not
used on this airframe. The switch to the flow lane on log120 stepped the
flown yaw by 5.9 deg and the position by 3.5 m, the two cores'
differences; the yaw target and Loiter's position target moved with
them, the yaw rate stayed within 2.2 deg/s and GPS moved 0.48 m in the
next 8 s. The flow lane then flew the vehicle for 148 s on log120 and 57
s on log124, landings included. Both logs replay exactly as flown.

## 2026-12-18: between a GPS lane and a flow lane, the throw quad's log22 (tier 1)

The throw quad (log22, 3408138/124) on the SFD beta's 4.7.4 refresh1
topup7 (`3e6a4e1e`, this PR at the beta's `864528982c`), set up as SFD-O4
is: `EK3_SRC_OPTIONS` 8, core 0 on set 1 (GPS) and core 1 on set 2
(flow), `EK3_OPTIONS` 478 with bit 1. Five selections on RC7, all in
Loiter in flight, each printing "EKF primary IMU0" or "EKF primary IMU1"
with `XKF4.PI` following; none disarmed, high not used. Its log21
switched between two GPS lanes, 0.01-0.09 m apart; here the lanes were
1.6-7.5 m apart in position, as a flow lane drifts, 0.10-0.53 m/s in
velocity, and up to 2.6 deg in yaw and 1.6 deg in pitch. `ATT.Yaw` and
`ATT.DesYaw` stepped together by the yaw difference. Loiter's position
error in the 3 s after each switch was at most 0.33-1.51 m, against
0.25-2.00 m in the 2 s before, and the rate errors in the 0.5 s after
were within those of the flight around them. It landed on the flow lane
and sat armed for 13.9 s at under 0.01 m/s. The log replays exactly.

## 2026-12-21: an IMU whose core runs on another gyro is refused

Two commits on `864528982c`, pushed as `68da6a95bd`:

| commit | subject |
|---|---|
| `afbadbba73` | AP_NavEKF3: refuse an IMU whose core has fallen back to another gyro |
| `68da6a95bd` | autotest: check the IMU switch refuses a core on another gyro |

A core whose own gyro fails runs on the first usable gyro, so selecting
its IMU reported that IMU while the core flew on another's.
`setPrimaryIMU()` now refuses it and says which gyro the core is using.
Once the cores have started it also refuses an IMU no core was started
on, as after an `EK3_IMU_MASK` edit waiting for a reboot. Found by
AP-Review on #35757, which stacks on this PR.

- SITL (tier 2): with IMU2's gyro failed its core runs on IMU0's, and
  the switch to IMU2 is refused; checked after the Replay comparison,
  which the failure is kept out of. On the SFD beta's topup19
  `EKF3PrimaryIMUSwitch` passes.
- Not flown: the SFD beta carries it from topup19 (2026-12-21), and no
  flight on it has used the switch yet.
- No AP-Review: the PR has no review label. AP-Review's round on #35757
  at `dcebe045fa` raises two points about this code, open there: an
  option 188 position held from boot is accepted before the cores start,
  so it can announce IMU1 for a core that comes up on IMU0's gyro, and
  the refusal checks the gyro but not the accel.
