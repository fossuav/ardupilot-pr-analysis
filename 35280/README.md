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
