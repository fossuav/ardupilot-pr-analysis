# PR #35614 - default Copter FLOW_ALT_MIN to just above the ground clearance (AP_NavEKF3/AP_OpticalFlow)

[ArduPilot/ardupilot#35614](https://github.com/ArduPilot/ardupilot/pull/35614),
opened 2026-12-09 at `a44984e5e6` (andyp1per:pr-flow-altmin-gndclr, on
master `0672b42626`). Four commits:

- `07e0ee74b8` AP_NavEKF3: a negative FLOW_ALT_MIN becomes
  `rngOnGnd / c.z + 0.05` with a downward range finder (DAL
  `has_orientation`), 0 without one. No behaviour change on its own: the
  old `get_alt_min()` clamped to 0..5.
- `acad1a4e0d` AP_DAL: the ROFH `AltMin` @Field documents the negative
  value.
- `b7194bb41d` AP_OpticalFlow: `get_alt_min()` passes a negative value as
  -1; the table default is -1 under `APM_BUILD_COPTER_OR_HELI`, else 0;
  @Range -1 5.
- `a44984e5e6` autotest: `OpticalFlowFocusAlt` asserts the default and
  flies two -1 legs.

Not flown. It is Andy's design from 2026-12-09: "default FLOW_ALT_MIN to
GNDCLEAR + 0.05 so that you can explicitly change it or turn it off".
The cause it answers is in `../34292/README.md` ("2026-12-09: the stuck
landing after a high flow climb is back") and `../34380/README.md`.

## Measured (SITL, tier 2, 2026-12-09)

On the PR head unless named.

| Check | Result |
|---|---|
| 12 Copter flow autotests | 12 pass |
| `OpticalFlowFocusAlt` on master `0672b42626` | fails: `FLOW_ALT_MIN want=-1 got=0` |
| the same on `acad1a4e0d` (EKF + DAL commits only) | fails, same assert |
| margin 0 | fails the GNDCLR 1.5 leg: groundspeed reached 1.36 m/s |
| margin 0.2 m | passes |
| margin 0.3 m | fails the GNDCLR 0.8 leg: groundspeed 0.16 m/s |
| limit fixed at 1.55 m (clearance ignored) | fails the GNDCLR 0.8 leg: 0.14 m/s |
| LOITER and LAND landings in range, default (-1) | 4 of 4 disarm, 13.0-15.2 s, no EKF or failsafe text |
| the same with FLOW_ALT_MIN 0 | 4 of 4, 13.2-15.2 s, none |
| `ScratchFlowHighLanding` on #34380's `893ca338bc` + the three library commits | 8 of 8 disarm, 96-97 s from about 120 m |
| Rover `OpticalFlow` | passes |
| rover, plane, sub, replay | build |
| copter with `AP_RANGEFINDER_ENABLED 0` | builds |

The margin rows bound the 0.05 m margin between 0 and about 0.25 m at a
1.0 m hover held within 0.1 m. The high-landing baseline (FLOW_ALT_MIN 0,
4 of 8 stuck) is the 2026-12-09 table in `../34292/README.md`.

`ModeFlowHold` failed twice in eight runs on an earlier version (v5,
the flow-test batch and one of seven repeats, "HEST did not converge",
10.61 m against 11.29 m and 10.76 m against 11.33 m) and passed five of
five on master; it passed in the v7 and v12 flow-test runs. Not
investigated further.

## Design, and what was rejected

- First version (v4): Copter set the default with `set_default_by_name`
  and AP_OpticalFlow resolved -1 from `AP::rangefinder()`. A stored 0 is
  lost at reboot: `AP_Param::save()` compares against the table default
  and stores nothing for 0, and boot then applies -1. Moved to the table.
- v5-v9: the EKF corrected for the flow sensor's offset, then for both
  sensors' offsets (`MAX(rngOffsetD, 0)` for the floor). Cold reads found
  three problems: the backend scan's `break` on a null backend skips
  RNGFND2 in Replay when RNGFND1 is unused (Replay creates backends only
  for logged instances); the scan can pair one range finder's offset with
  another's clearance (`ground_clearance_orient` prefers a healthy one);
  the floor, tilt and offsets were applied in a different order from the
  range. Dropped for the plain `rngOnGnd / c.z + 0.05`.
- v11 did not divide by the tilt; on the ground the range is
  `rngOnGnd / c.z`, so a 0.5 m clearance lost the margin past about 25
  degrees. v12 divides.

## Left open, stated in the PR

- No position offsets: exact with the flow sensor beside the range finder
  at or below the IMU, or with offsets zero. A flow sensor more than 5 cm
  above the IMU with offsets set is never gated (the floor clamps the IMU
  height to the clearance and the flow offset then adds to the range).
- With RNGFND1_MIN above the clearance the last centimetres come from the
  baro and IMU height.
- In flight, an EKF height at its floor while the vehicle is higher (stale
  terrain over falling ground, range finder out of range, or a downward
  sensor only in RNGFND3+, which the EKF does not read) stops the flow
  being fused; before, it was fused at a range far too small.
- On master the stuck landing has not been seen (the 27 m flow height
  limit keeps flights in range, 8 of 8 disarmed); it needs #34380.

## Review, 2026-12-09

Full `/pr-review` at `a44984e5e6`, verdict APPROVE (gate clean). Three
Claude reviewers and Codex cold reads on v9; a v12 Codex cold read and an
audit of the nine earlier findings: 8 closed, the tilt-order one partial
(the flow offset, documented). Reviewer claim refuted: "flow-only Copter
loses aiding 5 s after touchdown in every mode but LAND" - #35105
(merged 2026-11-18, in the base) makes a landed copter `onGround`, which
clears `takeOffDetected`; the in-range landings above show no failsafe.
Codex's "X-only bias lets the 1.5 m leg pass with the gate broken" is
refuted by the margin-0 mutant failing that leg.

Records of the SITL probes: `ScratchFlowHighLanding` and
`ScratchFlowLoiterLanding` are scratch tests, not committed.
