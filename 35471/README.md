# #35471 AP_NavEKF3: start flow aiding only on a usable flow sample

Opened 2026-11-30, head `98ba6b13d6` on `pr-flow-usable-sample`, on master
`1f4b0ca4d1`. Found by the SmallFastDrone PR interaction review of
2026-11-28 (zero-quality flow restoring relative-position validity), first
fixed on the SFD branch as refresh5 topup2 (`24e9c78bf4`, test
`b1ed90e793`).

## The defect

`readyToUseOptFlow()` tested `flowMeaTime_ms`, which every flow report past
the sensor rate limit moves, usable or not. A sensor sending only samples
that `writeOptFlowMeas()` rejects (quality 0, or a rate of 4.2 rad/s or
more) therefore re-entered `AID_RELATIVE` on the step after each 5 s flow
timeout, and the entry stamped `flowValidMeaTime_ms` and
`prevFlowFuseTime_ms`, so the filter reported a relative position with
nothing fused. Master has the same line.

The #34292 record (2026-09-10) traced the same arrival-against-fusion cause
behind its below-focus 5 s sawtooth; #35077's focus gate fixed that case
only.

## Evidence

- Tier 2, SITL, master `1f4b0ca4d1`: EK3_FlowNoUsableSampleNoAiding fails
  on master ("relative aiding restarted with the sensor reporting quality 0
  on the ground") and passes with the change. On the SFD beta base the
  in-flight leg failed the same way: three stop/restart pairs in 12 s of an
  AltHold hover at quality 0.
- The defect needs `delAngBiasLearned` true. With compass yaw, the Z gyro
  bias term held it false through a SITL hover, so the test runs without a
  compass, as many flow-only airframes do. On compass airframes the restart
  is masked that way.
- Master's 19 flow, throw and Replay tests pass with the change.
- Tier 1b, Replay (`--force-ekf3`) of the 423 cached flight log files
  through the SFD beta with and without the change: 418 identical, the five
  that change are four logs. In a throw among them aiding starts 1.0 s
  later, at the first usable sample (64.26 s against 63.22 s; the flown
  build started at 64.30 s). Mean velocity error to GPS from 62.5 to 68 s
  fell 3.20 -> 2.52 m/s (core 0) and 3.07 -> 2.33 (core 1); p95 8.76 ->
  5.45 and 8.06 -> 5.49. After 68 s core 1 replays the same, core 0 carries
  up to 10 deg more yaw for some 30 s and its mean error is 0.47 -> 0.53
  m/s: the extra second of AID_NONE at 6 m/s.

## Decisions

- `flowValidMeaTime_ms` rather than a new timestamp: it already means "last
  usable sample". Its init stamp cannot start aiding (`tiltAlignComplete`
  and `delAngBiasLearned` are false then) and its entry stamp follows a
  usable sample by under 200 ms.
- Not changed: samples under 4.2 rad/s but over `EK3_FLOW_MAX` are usable
  here and rejected at fusion, so they still time out and retry. The
  fusion-time `EK3_FLOW_MAX` gate is signed (a passing innovation admits
  -3 rad/s and rejects +3 at 2.5); deciding that is a separate change.
- User-visible: a sensor sending only failing samples on the ground now
  gives no relative position, so position modes refuse to arm; before, they
  could arm for most of each 5 s cycle.
- The two SIM_FLOW_QUAL commits are patch-identical to #33484's.

## 2026-11-30: AP-Review round 1 at `98ba6b13d6`, COMMENT

One minor: the commit and body said entry from absolute aiding on GPS
loss reads `readyToUseOptFlow()`. That entry exists on the SFD branch,
where #33568 adds it; master only drops from absolute aiding to none.
Confirmed against master's `setAidingMode()`. What changes on master is
which timers the relative-entry block restarts: with flow unusable and
body odometry usable, the body odometry ones. Reworded as `ecae1cc785`
with the below 0.5 m qualifier (force push to `8250f3e021`, the tree
unchanged), body updated, reply issuecomment-7287085515.

## 2026-12-08: ran with no difference on SFD-O4 log115 (tier 1b)

On the SFD beta at `f5dcbedb`, which carries this PR as topup2's
`24e9c78bf4`. SFD-O4's log115 (3408138/768) started relative aiding on
the flow lane twice, at boot and on the ground after a crash; Replay with
the change reverted is identical, as the flow was usable each time. The
throw quad's log21 (3408138/109) fused no flow. So neither flight shows
the change acting; its SITL evidence and the fleet Replay above stand.

## 2026-12-10: rebased onto master after #35599 merged

rmackay9's #35599 (merged 2026-12-09) took the two SIM_FLOW_QUAL commits
this PR carried from #33484's stack, patch-identical; they drop, 4 -> 2
commits. The test registration sits beside #35599's OpticalFlowQuality in
`Tools/autotest/arducopter.py`, a union. Onto master `e14e58d0f3`. SITL
(tier 2): Copter, plane, Replay, single-precision Replay and
AP_DAL_Standalone build; EK3_FlowNoUsableSampleNoAiding and
OpticalFlowQuality pass. Pushed `8250f3e021` -> `410eb5fb38` (force). The
description's "drop out when either merges" bullet was removed. Record of
the pass: `Tools/SFD/PR_STATUS.md` in the SFD beta, "2026-12-10".
