# 35280 - AP_RCProtocol: read CRSF in blocks rather than a byte at a time

PR: https://github.com/ArduPilot/ardupilot/pull/35280 (branch `pr-crsf-block-read`)

## 2026-12-08: clang-scan-build's null call, fixed by dropping a redundant test

CI's clang-scan-build failed at `2cf1a2c0a9` (run 46013077170) with one
finding outside the suppression list: "Called C++ object pointer is null"
at `AP_RCProtocol.cpp:447`, the `backend[_detected_protocol]->is_rx_active()`
call at the end of `check_added_uart()`. Master has the same call with no
finding.

Cause, from the analyzer's path notes: the PR's `read_blocks` test checked
`backend[_detected_protocol] != nullptr`. The analyzer took that as evidence
the pointer can be null, followed the false branch to the unchanged
`is_rx_active()` call, and reported it. The test was redundant:
`_detected_protocol` is only ever set to a protocol whose backend is
allocated (the pulse and byte detection loops, `detect_async_protocol()`,
IOMCU), and the rest of the file calls `backend[_detected_protocol]`
without a test.

Fix `c1f6cf2e6e`, on top: the test is dropped, nothing else changes.

- clang 18's analyzer on `AP_RCProtocol.cpp` with its SITL compile flags,
  scan-build's default checkers: 1 warning (the CI one) at `2cf1a2c0a9`,
  none at `c1f6cf2e6e`.
- test_crsf_block_read, test_ghst_timeout and test_sbus pass; Copter's CRSF,
  CRSFLinkRate, CRSFResync and CRSFParameterMenu pass at `c1f6cf2e6e`.
- No change in behaviour, so no SITL A/B beyond those tests.
- Quick /pr-review: mechanical gate clean; a Codex cold read of the commit
  alone found nothing, after checking every `_detected_protocol`
  assignment; APPROVE.

## 2026-12-23: one read path, after peterbarker's review

peterbarker objected to the two paths (a block read for CRSF, a byte read
for the rest) as technical debt, and asked for a base class
`process_bytes()` that calls `process_byte()`, with every backend given
whole blocks, search included:
[comment](https://github.com/ArduPilot/ardupilot/pull/35280#discussion_r5028655142).

### Why every backend can't simply be given blocks

A block read does not add latency, it hides latency that is already there.
FPort, FPort2, GHST and SRXL2 refuse to answer a poll they have got to too
late, as the reply would collide with the next control frame. They date the
poll with `receive_time_constraint_us()`, which on ChibiOS works back from
the last receive by the bytes still in `available()`. Bytes already moved
into a block have left that count, so a late poll looks fresh. A tight loop
of single reads does not have the problem, as the count drops a byte at a
time.

| Protocol | Reply limit | Unread bytes that use it up |
|---|---|---|
| GHST, 420k baud | 1 ms | about 42 |
| SRXL2, 115200 | 2 ms | about 23 |
| FPort, 115200 | 2.5 ms | about 29 |

All fit in one 64 byte block. This is arithmetic from the source (tier 3),
not measured. AP-Review's first round (`ed0dab9df7`, 2026-11-19) had it as
its blocking finding, when that version block-read every protocol.

Moving the four over would mean telling them how many bytes of the block
are unprocessed and adding that to the constraint. Not done here: four
telemetry protocols to change and retest, none of which needs the speed.

### What was done instead

`f2886a210e`: one read loop and one `process_bytes()`. Each backend gives
the most bytes it takes per read, `max_block_len()`, 1 by default and 64
for CRSF. `takes_byte_blocks()` is gone and no other backend changes.
Proposed and then announced as pushed in peterbarker's thread; no answer
yet.

`9b96bbfdef`: fixes a race `f2886a210e` introduced, found by the Codex cold
read in a quick /pr-review. The read size was chosen first, then
`process_bytes()` looked at the clock again, so with multi-receiver support
the 200 ms search timeout could fall between the two and hand a block read
for CRSF to every backend. Reproduced in a throwaway build: the old code
switched to GHST from a CRSF block, the fixed code does not. A block now
only goes to the protocol it was read for, and is dropped if that protocol
has been disabled since.

Left alone from the same review: calling `process_byte()` directly on the
CRSF backend now does nothing, as CRSF only overrides `process_bytes()`.
Nothing in the tree does so; the frontend always calls `process_bytes()`.

### Tests

- `test_uart_block_read` (new) records the size of the reads made of a fake
  UART. Its three cases were each seen to fail with the thing they guard
  removed.
- The 200 ms race has no committed test: `should_search()` never switches
  protocol in a unit test build (`APM_BUILD_UNKNOWN`). The committed case
  disables CRSF between the read and the processing instead.
- Two traps when writing GHST cases: it needs three frames to be detected,
  and holds what the search fed it for 10 ms. The first two versions of the
  test passed with the guard removed because of these.
- At `9b96bbfdef` the four RC protocol unit tests pass, as do Copter's
  CRSF, CRSFResync, CRSFLinkRate, CRSFParameterMenu, SerialPassthroughRCIN
  and RCProtocolFailsafe.
- Flash against `c1f6cf2e6e`: MatekH743 copter -40 bytes, iomcu-f103 +8. The
  PR's totals, about 396 and 224, are derived from the earlier 436 and 216.

### Open

- The bench figures (rcin 15.8% to 7.2%) are from the two-path version. The
  Tracer run on the H743 needs repeating on the single path.
- One run of the `RCProtocolTest` example at `9b96bbfdef`'s code hung until
  its 60 s timeout; it normally takes under 3 s. Not reproduced in about 170
  more runs, nor in about 170 of master's code. Cause unknown, so not shown
  to be this PR or not to be.
- `9b96bbfdef` has had no independent review; CI was still running on it.

## 2026-12-23 (later): AP-Review round 7, and the squash

AP-Review gave COMMENT at `9b96bbfdef`: the single read loop and its timing
argument hold, four minor points.

| Finding | Outcome |
|---|---|
| An `RC_PROTOCOLS` change part way through a read drops the rest of that read, up to 191 bytes | Rejected by Andy: the parameter does not change during a read, and at worst it is a few ms of RC data |
| `test_crsf_block_read` does not build with CRSF off | Fixed, confirmed to fail before |
| Its fixed start time freezes the clock on `--gtest_repeat` | Fixed. SITL lets a stopped clock go back, so it did not show there; the Linux HAL does not |
| Fold the later commits into the ones they change | Done |

The rejection is answered on the PR:
[comment](https://github.com/ArduPilot/ardupilot/pull/35280#issuecomment-8007722701).

`process_bytes()` still drops a block whose protocol was disabled after the
read, the same edge case as the rejected finding. Its test,
`block_not_searched`, is the only committed one near the search race, so
both were kept in the squash; whether they stay is Andy's call.

Head is now `96d995c03d`, 7 commits, force-pushed over `9b96bbfdef`. The
tree is identical to the one before the squash (`f600dd5987`, kept locally
as `pre-squash/pr-crsf-block-read-20261223`).

| Now | Was |
|---|---|
| `9ca7439e44` blocks in the frontend and base class | `e6c3ff2596`, `c1f6cf2e6e`, most of `f2886a210e` and `9b96bbfdef` |
| `ddef75c036` CRSF parser | `badb98dc7c`, CRSF part of `f2886a210e` |
| `293368be56` CRSF block test | `58d3741712`, `f600dd5987` |
| `f13c4e31a5` UART read size test | the test from `f2886a210e` and `9b96bbfdef` |

The first two hold code that has not been on the bench. The Tracer figures
were taken on the two-path code before the squash, and are not evidence for
the single read loop until the run is repeated.
