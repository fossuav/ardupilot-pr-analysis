# The speed accuracy check (2026-12-18)

Scripts behind "Widening the check by the receiver's speed accuracy
instead" in `../../README.md`. Data paths come from `FORENSIC_DIR` (the
logs, the Replay binaries and every output directory below it) and
`REPLAY_FLEET_DIR` (the log-analyze skill, for its BIN parser); the logs
are listed in `FORENSIC_DIR/acro/fingerprint.txt` and `FORENSIC_DIR/lag/`
as for `../forensic`.

The experiment:
- `exp_master.patch`: the experiment on the PR head `d768eba227`, as
  commit `01993bdd2a`: `EK3_OPTIONS` bit 5 adds the speed accuracy
  squared to the GPS velocity check while the lag estimate exceeds 1 m/s,
  bit 6 always.
- `exp_apply_topup7.py`: the same on the SFD 4.7 tree, bits 9 and 10.
- `sitl_sacc_patch.py`: SITL's NAV-PVT speed accuracy in mm/s, and a
  0.2 m/s floor, for the second SITL round only.

Replay:
- `run.py`: four arms per log (off, the deweighting, gated, always),
  `AB_PASS` naming the output directory and `AB_PARMS` adding overrides
  (`EK3_GLITCH_RAD=25` for the second pass). `Replay.ab.topup7` and
  `Replay.ab.rp2350` are the two trees built with the experiment and
  `../forensic/forensic_replay_print.patch`.
- `score.py`: rejections, ratios, logged SV, velocity against the GPS
  shifted by its lag, glitch flags and EKF messages per quad.
- `score_imu.py`: velocity against the IMU's own, drift-corrected to the
  GPS over +-4 s, for both passes.
- `vdiff.py`: how far each arm moved the EKF velocity from off.
- `run_eq.py`: the PR's new bit 4 against the experiment's bit 5, on one
  master-based tree.
- `run_sw.py`, `gate_share.py`: the sweep of `GPS_HIGH_G_LAG_S` and
  `GPS_HIGH_G_MIN_ERR_MPS` (Replays built with each changed), and how
  often each would hold the gate open.
- `run_t8.py`: SFD topup8's bit 8 on the SFD-tree logs, to compare with the
  experiment's gated arm.

SITL (`AP_WORKTREE` at the experiment, built for SITL; run each under
`unshare -rn sh -c 'ip link set lo up && ...'`, one at a time):
- `sitl1_run_all.sh`, `tab_imufault.py`: `../imufault.py` for four arms
  and four biases.
- `sitlverr_run_all.sh`, `gpsverr.py`, `tab_verr.py`: a GPS velocity error
  the receiver reports, in a hover.
- `sitl2_run_all.sh`, `tab_imufault2.py`, `tab_verr2.py`: both again with
  `sitl_sacc_patch.py` applied, two runs per cell.

The 1.2 s time constant and the rename (2026-12-19):
- `run_sw.py` takes `SW_PASS`, `SW_ARMS` and `SW_PARMS`: `sw25` is the
  sweep's off, 0.6 s and 1.2 s arms at `EK3_GLITCH_RAD` 25.
- `run_t8.py` takes `T8_BIN`, `T8_ARM`, `T8_PASS` and `T8_PARMS`: `t8x`
  is SFD topup8 rebuilt with `GPS_HIGH_G_LAG_S` 1.2 (`Replay.topup8_12`),
  `t8x25` that and topup8 itself at `EK3_GLITCH_RAD` 25.
- `mk_cmb.py`: `cmb0` and `cmb25`, all 112 logs as off / 0.6 s / 1.2 s,
  linked from the passes above (SFD-tree logs from `ab`/`ab25`, `t8ab`/
  `t8x25` and `t8x`/`t8x25`; the RP2350 logs from `sw`/`sw25`).
- `sw_count.py`, `ekfdiff.py`: logged rows with SV >= 1 and the EKF
  messages that moved, per quad.
- `score_imu.py` takes `IMU_PASSES` and `IMU_ARMS`.
- `sitl12_run_all.sh`: the gated arm of the second SITL round again with
  the experiment tree at 1.2 s.

The self-review round (2026-12-19):
- `steady_gate.py`: how often the gate is open where the GPS showed under
  `STEADY_MSS` (default 1.0) for the previous 4 s.
- `sitln2_run_all.sh`: the capped check in SITL (`AP_WORKTREE` at the PR,
  `sitl_sacc_patch.py` applied).
- `port_variant.py`: the PR's block on the topup8 tree, with variant A or
  B of the cap, for the comparison in `../../README.md`.
- `run_sw.py` takes any arm name in `SW_ARMS` as `Replay.sw_<name>`.

The corpus (2026-12-19):
- `corpus_ab.py REPLAY LIST OUTDIR BIT [JOBS]`: every log with the bit
  cleared and set, the rest of `EK3_OPTIONS` as logged; keeps the re-run
  cores' XKF1 and XKF4, the GPS, the MSG and Replay's EKF3 lines.
- `corpus_score.py OUTDIR LIST`: per log and per vehicle, rejections,
  changes of primary, EKF messages other than Replay's lane switch lines,
  velocity and position moved, and velocity against GPS.
- `calm.py`: velocity against GPS where both arms are within 5 m/s of it.
- `lane_score_prototype.patch`: the lane score on the unwidened ratio, on
  the PR head `3e2fb96f89`; `sitllane_run_all.sh` its SITL cases.
