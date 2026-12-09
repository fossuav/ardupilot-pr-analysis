# PR #35146 - EKF3 stops aiding at once on a source set with no horizontal source

Analysis archive for [ArduPilot/ardupilot#35146](https://github.com/ArduPilot/ardupilot/pull/35146).

Opened 2026-11-12 at `f7dc1426d7`, three commits on master `eec26aee01`,
branch `pr-ekf3-no-horiz-source`. From the SFD beta's refresh15 topup2
(`75a0d0e5a2`, `7f7108a9ef`, test `959baa8c4a`), where it was carried
in the #33484 area; a standalone PR by decision, as it needs nothing
from #33484. Unflown.

## What it does

A source set with nothing to measure the horizontal position or
velocity (`AP_NavEKF_Source::haveHorizPosVelSource()` false) ends
absolute and relative aiding in the same update as the switch. Before,
the EKF dead reckoned on it as on a dropout: 15 s in absolute aiding,
5 s in relative aiding. Absolute aiding carries on where air data can
carry dead reckoning: while the wind states are estimated, or airspeed
or drag was fused in the last 7 s (`minTestTime_ms`).

The helper commit is the same patch (patch-id `680cf4c4679f`) as
#32514's first new commit of 2026-11-12, which moves
`has_horiz_pos_vel_source()` onto it.

## Flight evidence that motivated it (tier 1, from the SFD record)

On the throw quad's logs 15-16 (2026-11-12, topup1), held still in the
hand after arming on THROW_SRC_INI's set with nothing horizontal, the
EKF velocity was over 1 m/s out 4-7 s after arming and 5-9 m/s by
12-13 s; log15's first throw braked on it and struck the ground, and on
log16's first throw the 15 s timeout fell at the release (`../33484/`,
`../32475/`). Replay against topup1 on the 4.7-based beta: 352 of 355
logs unchanged; two throw flights stop aiding at the switch into throw,
throws within 0.1 m/s; a flight switched to a set with nothing stops
aiding at the switch instead of 5 s later.

## SITL, 2026-11-12 (tier 2)

| test | with | without |
|---|---|---|
| EK3_NoHorizontalSourceStopsAiding, stop after the switch from the GPS set / from a flow set, timed from the log (EV 87 to "stopped aiding") | 0.00 s / 0.00 s | master 14.97 s / 4.96 s; relative branch reverted 0.00 s / 4.93 s |
| EK3NoHorizontalSourceDeadReckons, plane with ARSPD_USE 0, 20 s on the empty set | no stop | exemption by recent air data only: "stopped aiding" 20 ms after the switch |

The first version of the copter test used 2 s statustext waits, which
passed on a mutant whose stop came 4.9 s after the switch: timing from
the log replaced them.

## Review rounds (2026-11-12)

- Round 1 (Claude reviewer, Codex cold read): must-fix, planes with no
  airspeed sensor lost synthetic airspeed dead reckoning, as that
  fusion starts only once the wind is no longer observable, about 7 s
  after a switch, and the exemption tested recent air data fusion.
  Fixed with the wind state exemption. Should-fix: the helper's comment
  said "fuses" for a configured source (reworded; GPS velocity with
  POSXY not GPS, and flow with EK3_FLOW_USE not 1, still count, the old
  conservative direction); Replay evidence labelled as 4.7; a relative
  aiding leg added; comments trimmed.
- Round 2: must-fix, a QuadPlane's assist turns fly forward off, and
  with it the wind states, so the stop fired mid-assist and could not
  be undone on that set. Recent air data fusion was added back beside
  the wind states. Untested in SITL. Messages corrected: relative aiding
  does fuse air data, but its timeout never counted it; the Replay
  counts; entering no aiding still zeroes the velocity and takes the
  height from the baro, now at the switch.
- Not raised as code: a three-position switch whose middle is such a
  set now costs that stop whenever it rests there; stated in the PR.

## 2026-11-13: flown at every switch into THROW (tier 1), the stop keeps its height (tiers 1b, 2)

Flown on the SFD beta's refresh16 topup1, the throw quad's logs 17-19:
every switch into THROW printed "EKF3 IMU0 stopped aiding" within 4 ms,
before arming (seven switches). The reviewed `c47b3cf03e` has flown.

AP-Review at `f7dc1426d7`: the stop goes through the AID_NONE entry,
which sets the height from the raw baro, where height fusion takes out
the baro's offset from the height source in use and, with
`EK3_OGN_HGT_MASK` bits 0 and 2, adds the GPS datum correction. A copter
in ALT_HOLD on GPS height with the baro 5 m off dropped 3.4 m at a 3 s
switch to an empty set. First the commit #32768 carries, taking the
offset out of that height, was carried here (`1c0016f360`: 0.07 m
against 3.3 m); AP-Review then measured baro height with mask 5 and a
drifted baro still stepping 3.4 m (a 2.2 m drop). Replaced by keeping
the height at this PR's own stop, marked where the stop is made: the
stop at the switch, or when the air data that carried dead reckoning on
such a set stops. A stop on the loss of attitude aiding still resets.
A first version that skipped the reset whenever the set had no
horizontal source would also have changed a plane whose air data dead
reckoning on such a set later times out (a cold review), so it is
narrowed to the stop itself. The carried commit is dropped.

EK3_NoHorizontalSourceKeepsHeight (tier 2): within 0.00 m on GPS height
with the baro put 5 m off in flight, and 0.08 m on baro height corrected
to GPS after a 3 m drift; with the reset, 3.30 m and 1.87 m, each case
run on its own. The beta carries #32768's offset change, so there the
GPS case holds without this (0.07 m) and the drift case moves 1.80 m
against 0.09 m. Replay of 369 logs through the beta with and without
(tier 1b): 364 identical; the throw quad's logs 13-16 and one indoor
drop throw move, the EKF height by at most 0.32 m and its error to GPS
height by at most 0.03 m.

Heads: `f7dc1426d7`, `1c0016f360` (the carried commit), `314b2a8a31`
(the kept height, `7ce21209cd`, and its test).

## Open

- The kept height has not flown; the beta carries it from topup2.
- No QuadPlane or drag fusion test.

## 2026-11-25: rebased onto master, pushed `718eed6734`

Force-pushed `314b2a8a31...718eed6734` on `pr-ekf3-no-horiz-source`, onto
master after the 11-24 and 11-25 merges. Dropped `7ce21209cd` (keep the
height when no horizontal source stops aiding) and its test `314b2a8a31`.
#35347, merged 2026-11-25, takes the baro offset out of the AID_NONE height
reset and adds the EKF origin height correction, which removes the step
those commits avoided. A/B at the rebased head with the commit reverted
(SITL, tier 2): `EK3_NoHorizontalSourceKeepsHeight` stays within 0.08 m in
both cases (GPS height with the baro 5 m off; `EK3_OGN_HGT_MASK` 5 after a
3 m drift), against 0.00 and 0.09 m with the commit and 3.3 and 1.9 m
before #35347. `EK3_NoHorizontalSourceStopsAiding` and Plane
`EK3NoHorizontalSourceDeadReckons` pass at `718eed6734`. Description
updated and a comment posted (issuecomment-7159907570).

## 2026-12-09: dev call, a mainline case for the stop, pushed `28dadbece9`

At the 2026-12-09 dev call Randy asked why the EKF should not keep aiding
while it can. Asked for a case independent of throw mode, so the answer
is a bad outcome of dead reckoning on master rather than a demonstration
that the PR stops. Base master `7250f9d47a`, PR head `718eed6734`, SITL
copter binaries built at each and swapped in one worktree.

Probes (SITL, tier 2, scratch tests not committed):

- Arming in LOITER on a set with nothing horizontal is not a case: master
  drops the horizontal position on the ground within 10 s of the switch and
  arming is refused on both builds.
- Holding in LOITER on GPS, then switching to a compass and baro set
  (`EK3_SRC2_POSXY` 0, `VELXY` 0, `POSZ` 1, `VELZ` 0, `YAW` 1): on master
  the variance failsafe lands the copter 8.6 s after the switch with an
  ideal IMU. With `SIM_ACC{1,2,3}_BIAS_X` 0.3 m/s/s set at the switch, an
  accel error the EKF has not learned and of the size the throw quad's
  hand-held flights showed (over 1 m/s within 7 s), the EKF reported
  0.84 m of drift while the copter had moved 12.7 m when the failsafe
  fired.

### Measured and rejected: where the copter lands

A test asserting the copter lands near the switch point does not
discriminate. Distance from the switch to touchdown, one run each:

| | ideal IMU | 0.3 m/s/s bias |
|---|---|---|
| master `7250f9d47a` | 5.8 m | 12.5 m |
| PR `718eed6734` | 4.0 m | 15.5 m |

In LAND without a position the copter drifts on either build. The first
probe's table, given in the session, had the PR landing 0.0 m and 0.2 m
from the switch; its sampling loop broke once the PR stopped sending
`LOCAL_POSITION_NED`, and those two numbers are wrong. The case for the
PR is the position it no longer reports, not where it lands.

### The test: `EK3_NoHorizontalSourceReportsNoPosition` (`28dadbece9`)

Holds in LOITER on GPS for 10 s, injects the 0.3 m/s/s bias, checks LOITER
and an absolute position, switches to set 2, and lets the EKF failsafe
land. A message hook sees every message from before the command; the
clock starts at the command's ACK. It fails if any `EKF_STATUS_REPORT`
claims a horizontal position (absolute or relative), or any
`LOCAL_POSITION_NED` arrives, more than 1 s after the ACK, or if status
reports stop for more than 1 s. It reports how far the claimed position's
error grew since the switch against `SIMSTATE`.

| run, committed test | position reported valid | error growth | AHRS gives a position |
|---|---|---|---|
| master `7250f9d47a`, two runs | 6.8, 7.0 s | 8.1, 8.2 m | 14.8, 15.0 s |
| PR `28dadbece9`, two runs | none | none | none |

Longest gap between status reports 0.20 s in every run. The test changed
between runs as the review below found gaps; the earlier versions gave
master 6.6-7.2 s and 7.3-8.2 m over eight runs, and the PR at most 0.2 s,
all reports sent before the switch reached the EKF, over six. A version
that began sampling after `run_cmd` and `get_sim_time` reported 0.0 s on
both builds: the waits had drained the reports it needed.

Logs of the final run on each build, SITL:
`data/sitl-2026-12-09/EK3_NoHorizontalSourceReportsNoPosition-master-7250f9d47a.BIN.gz`
(variance failsafe first, "stopped aiding" after it) and
`...-pr-28dadbece9.BIN.gz` ("stopped aiding" first, then the failsafe).

Codex cold reads, three rounds on the test. Taken: check
`EKF_POS_HORIZ_REL` as well as `ABS`; judge validity on every status report
rather than on `LOCAL_POSITION_NED`; a hook so `run_cmd` cannot drain
reports; fail on how long a position is claimed, not only on its error;
stop observing at disarm, before the new boot's clock restarts; start the
clock at the ACK, as `run_cmd` may wait out a backlog before sending;
fail on a gap in status reports rather than on a count; count
`LOCAL_POSITION_NED` (master gives one for 15 s, the PR none), after
dismissing it once; check GPS still holds just before the switch; take the
baseline there; drop the trailing reboot, as the setup reboot already
schedules one at context pop. Rejected: the 0.1-0.2 s quantisation of the
cached `SYSTEM_TIME` (raised twice), as the grace is 1 s against outcomes
of 0 and 7 s; checking `get_location()` through `UTM_GLOBAL_POSITION`
for the fence, as outside what the test claims.

Pushed `718eed6734..28dadbece9` (fast-forward). Comment posted
(issuecomment-7553087826). Description rewritten to open with the LOITER
case, throw mode kept as the real-flight example; "Not yet flown" kept.
