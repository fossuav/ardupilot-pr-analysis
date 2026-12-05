# PR #35565 - Plane: rate-limit the bad launch attitude report

[ArduPilot/ardupilot#35565](https://github.com/ArduPilot/ardupilot/pull/35565),
opened 2026-12-05 at `b0c3287a31` (andyp1per:plane-bad-launch-msg, on
master `50199ec623`). There are two commits:

- `4002e467a9` is the change in `ArduPlane/takeoff.cpp` and `Plane.h`.
- `b0c3287a31` is the autotest `TakeoffBadLaunchReport`.

The PR has not flown.

## What it fixes

"Bad launch AUTO" was sent on every loop while TAKEOFF's attitude check
failed. `no_launch` clears the launch timer, and the next loop, still past
`TKOFF_THR_MINACC` (or at once with it 0, the default), starts it again.

Found in the flight wing's logs 46 and 47 of 2026-12-05
(`../32995/bench-2026-12-05-wing.md`, section 3): 44 messages in 0.21 s
at a 200 Hz loop rate, 192 over the two logs.

The fix sends the report at most every 2 s with
`AP_HAL::timeout_expired()` and its own timestamp. `last_report_ms` is set
by the "Armed AUTO" sent on the same loop, so sharing it would hide the
report. The report also says which attitude failed: "Bad launch AUTO,
pitch 0 roll -45".

## Measured (SITL, 2026-12-05)

The test throws the catapult plane with `AHRS_ORIENTATION` 42 (Roll45), so
the AHRS sees 45 degrees of roll against the check's 30.

| | master | PR |
|---|---|---|
| "Bad launch AUTO" reports from one throw | 99 | 1 |
| launch refused | yes | yes |

The test fails on master and passes on the PR.

## Review, 2026-12-05

A full `/pr-review`: one Claude reviewer and Codex cold reads, then a
second round on the fixed tree with an audit (9 of 9 closed).

- The subject changed from "report ... once": it reports at most every
  2 s.
- With `TKOFF_THR_MINACC` 0 the flood lasts as long as the attitude is
  bad, not just the launch push.
- The changes taken were `GCS_SEND_TEXT`, `timeout_expired`, and rounded
  angles. The test now allows at most two reports, because the catapult
  pushes for 2 s against the 2 s limit, and checks the reported roll and
  that the launch is still refused.

Answered and not changed:

- **"The first report is suppressed in the first 2 s of uptime"**
  (Codex). True of `timeout_expired(0, now, 2000)`, but unreachable. An
  AUTO launch needs a 3D GPS fix and arming first, and the neighbouring
  `last_report_ms` behaves the same. The timestamp is zeroed by the
  memset on disarm, so a re-arm starts fresh.
- **"The test does not pin the 2 s period"** (Codex). The catapult's 2 s
  push cannot tell a 1.5 s limiter from a 2 s one. The test's job is the
  flood: 99 reports against at most 2.

## Reproduce

Run these in a checkout of the PR:

```
./waf configure --board sitl && ./waf plane
Tools/autotest/autotest.py test.Plane.TakeoffBadLaunchReport
```

To see it fail, take `ArduPlane/takeoff.cpp` and `ArduPlane/Plane.h` from
`50199ec623`, rebuild and run it again.
