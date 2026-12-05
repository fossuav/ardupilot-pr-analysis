Title: RC_Channel: add an aux function to select the EKF primary IMU

### Summary

If you fly more than one EKF3 lane and want to choose from your transmitter which one the vehicle uses, today you have to change `EK3_PRIMARY` from a GCS or a script. `RCx_OPTION` 188 (EKF Primary IMU) sets it from a switch: low, middle and high make primary the core running on IMU0, IMU1 and IMU2, the numbering the EKF's messages use. With every IMU in `EK3_IMU_MASK`, as by default, that is cores 0, 1 and 2. Disarmed, the primary moves at once. In flight it needs `EK3_OPTIONS` bit 1 (manual lane switching), as a change to `EK3_PRIMARY` does, and without it the switch is refused and says why. This was asked for on #34456, which now only refuses a source set selection that cannot take effect.

### Classification & Testing (check all that apply and add your own)

- [x] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested manually, description below (e.g. SITL)

`EKF3PrimaryIMUSwitch`, with three IMUs and the first left out of `EK3_IMU_MASK`, so core 0 runs on IMU1 and core 1 on IMU2:
- Disarmed, the switch moves `EK3_PRIMARY` and the logged primary core (`XKF4.PI`) to the core on the IMU selected.
- IMU0, which no core runs on, is refused, also over `MAV_CMD_DO_AUX_FUNCTION`.
- Armed, a change is refused until `EK3_OPTIONS` bit 1 is set, after which the switch moves the primary while armed.
- With another estimator configured the switch is refused.
- No `EK3_PRIMARY` change is logged inside a DAL frame, and Replay of the test's log passes `check_replay.py`.

Without the frame ended before the change, all three changes are logged inside their frames and the test fails there. Flash: +412 bytes on MatekF405, +476 on Pixhawk1-1M. It is compiled out without EKF3.

### Description

Detail for reviewers below; not needed to review the change in outline.

The switch sets `EK3_PRIMARY` with `set_and_notify()`, for this boot only: nothing is saved, and the switch's first read at boot sets it again. Core i runs on the i-th IMU set in `EK3_IMU_MASK`, so the core is the count of mask bits below the IMU's. Until 2026-11-30 the switch named cores; naming IMUs keeps a position on the same sensor when the mask leaves one out, and matches the "EKF3 IMUn" the EKF's messages print.

The change is logged as a parameter, and Replay applies it from that PARM message, so there is no new Replay event. Replay runs a frame's EKF update when it reads the frame's end, which is logged only when the next frame starts, so the EKF ends its current frame before setting the parameter, as an event does. Without that, Replay switched cores one update before the vehicle.

A refusal is reported where its reason is known: the EKF for an IMU no core runs on or a change while armed without bit 1, AHRS when EKF3 is not the configured estimator. AHRS passes the vehicle's armed state as it is now, which the DAL holds only as of the last EKF update.

An RC switch can be read before the EKF cores start, when `EK3_IMU_MASK` has not yet been trimmed to the IMUs present. Until then an IMU the mask names is taken, and if it turns out to be missing the EKF falls back to core 0, as it does for any `EK3_PRIMARY` with no core.

No Lua binding is added, as a script can already set `EK3_PRIMARY`. 188 is the next free aux function number.
