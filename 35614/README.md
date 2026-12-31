# PR #35614 - default Copter FLOW_ALT_MIN to just above the ground clearance (AP_OpticalFlow/Copter)

[ArduPilot/ardupilot#35614](https://github.com/ArduPilot/ardupilot/pull/35614),
opened 2026-12-09 at `a44984e5e6` (andyp1per:pr-flow-altmin-gndclr, on
master `0672b42626`); redesigned and force-pushed 2026-12-10 at
`60935eaa0d` (below). The first version's four commits:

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

**Superseded 2026-12-31 by a fixed default and a pre-arm check: see the last
section.**

Not flown. It is Andy's design from 2026-12-09: "default FLOW_ALT_MIN to
GNDCLEAR + 0.05 so that you can explicitly change it or turn it off".
The cause it answers is in `../34292/README.md` ("2026-12-09: the stuck
landing after a high flow climb is back") and `../34380/README.md`.

## 2026-12-10: redesigned as a default Copter sets, pushed `60935eaa0d`

rmackay9, talking to Andy on 2026-12-10, was happy for the default to be
set at startup to the ground clearance plus 5 cm and documented. Rebuilt
on master `2def6cfed0` and force-pushed over `a44984e5e6` (lease pinned).
The EKF and DAL commits are gone; Replay reads FLOW_ALT_MIN from ROFH.

- `2d825705a5` AP_OpticalFlow: `set_alt_min_default()` calls
  `set_default()` then `notify()`, so a GCS that read the parameter first
  sees the value. The @Description says what Copter sets, once per boot
  before arming, from the first downward range finder; "Ignored on the
  ground" (master said "before takeoff", wrong since #35105).
- `a0751914e9` Copter: in `read_rangefinder()`, once, while disarmed,
  with flow enabled and a downward backend: `ground_clearance_orient() +
  FLOW_ALT_MIN_ABOVE_GNDCLR_M` (0.05, reason in the comment: tilt at rest,
  48 deg at 0.1 m clearance, 24.6 at 0.5 m). One bool in Copter.
- `60935eaa0d` autotest: `OpticalFlowFocusAlt` checks 0 with no range
  finder, then the default legs first (GNDCLR 0.8 m: 0.85 m, fused at a
  1.0 m hover; 1.5 m: 1.55 m, not fused), then a 0 set over the 1.55 m
  default survives a reboot, then master's 3.0 and 1.0 m legs.

Why not at initialisation (v13 did it in `init_rangefinder()`): CAN
starts before `init_ardupilot()`, and a DroneCAN range finder's backend
is created on its first reading, so `find_instance()` at init finds it on
some boots and not others. Andy chose "set once before arming" over
documenting that or skipping DroneCAN.

Correction: the v4 rejection below ("a stored 0 is lost at reboot") was
wrong for a ground station. `handle_param_set()` forces the save
whenever the value changes (`GCS_Param.cpp`), so a 0 written over a
runtime default is stored and `set_default()` leaves it. It holds only
for saves that do not force: a script's `set_and_save()`, a MAVFTP
upload (`save_sync(false, false)`) and CRSF, which compare with the table
default 0 and store nothing unless the parameter was stored before. The
PR description states that limit; the 2026-12-09 description's claim was
replaced.

Measured on v14 (`1dfe692154`; v15 adds only the notify and comments,
and `OpticalFlowFocusAlt` and the leak check were rerun on it):

| Check | Result |
|----|----|
| `OpticalFlowFocusAlt` | passes (v14, v15); fails on master at the 0.85 assert |
| mutant `set()` for `set_default()`, asserts out | fails the 0 leg |
| mutant margin 0.0 / 0.3, asserts out | fails the 1.5 m leg / the 0.8 m leg |
| next test in the same SITL session (one step, no wipe) | FLOW_ALT_MIN 0 after v14/v15; 1.55 after v13's test (leak, fixed by recording 0 before any default) |
| 12 Copter flow tests | pass |
| LOITER and LAND landings in range | 4 of 4, disarmed 13-15 s, no EKF failsafe |
| high landings on #34380 (`893ca338bc`) + v14 | 8 of 8 from 119 m, 96-97 s (4 of 8 with FLOW_ALT_MIN 0, 2026-12-09) |
| builds | heli, plane, rover, sub, replay; copter with `AP_RANGEFINDER_ENABLED 0` and `AP_OPTICALFLOW_ENABLED 0` |

Review (full `/pr-review`, Claude per-commit and whole-diff readers,
Codex cold reads and an audit of every earlier finding): APPROVE at
`60935eaa0d`. Refuted: "an armed copter on the ground hits an EKF
failsafe after 5 s" (VehicleStatus.cpp:380: a landed copter is onGround,
so `takeOffDetected` is false; the in-range landings show no failsafe).
Taken: the DroneCAN timing, the commit message's "on the ground" claim,
the narrower "0 kept" wording, the `optflow.enabled()` gate (no
`add_default` allocation without flow), the GCS notify, the test leak.
Left, and stated in the PR: position offsets, two downward range
finders (the one found first, preferring one in range), a GNDCLR set
too high stops flow below it in flight, non-forcing saves of 0. Noted
only: the default could race a PARAM_SET pending on the I/O thread in
the moment a late DroneCAN range finder first reports; the bool is
declared in builds without range finder support.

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

## 2026-12-10 (later): v16, `bad8eb3031`

Force-pushed over `60935eaa0d`, still three commits. Folded in: the
FLOW_ALT_MIN description says "Ignored before takeoff is detected and
once the vehicle is detected as landed" (AP-Review's minor on #34380:
the gate applies from touchdown until the land detector completes), and
OpticalFlowFocusAlt sets SIM_TERRAIN 0. Without that the test failed
every time in a checkout holding SITL terrain tiles: the range finder
reads above the terrain while the hovers are judged above home, against
5-15 cm margins. With it: passes on the head there, fails on master at
the 0.85 assert. Codex had flagged the terrain case at v13; it was set
aside as low risk and should not have been.

## 2026-12-31: a fixed default and a pre-arm check, `b340516b40`

rmackay9 (2026-12-24, 2026-12-29) disliked a parameter changing itself and
suggested a pre-arm check. Four commits on master `e7777fe4a9`:

- `Copter::load_parameters()` defaults FLOW_ALT_MIN to 0.15 m with
  `set_default_by_name()`: RNGFNDx_GNDCLR's default plus the 0.05 m margin.
- `AP_Arming_Copter::parameter_checks()` fails with "FLOW_ALT_MIN not above
  RNGFND GNDCLR" when flow is enabled and FLOW_ALT_MIN is above 0 but no
  higher than `ground_clearance_orient(ROTATION_PITCH_270)`.
- The parameter text, and `OpticalFlowFocusAlt` for the default, the check and
  a stored 0.

Gone: `set_alt_min_default()`, the `read_rangefinder()` code and its flag. The
DroneCAN timing no longer matters, as the range finder pre-arm check refuses
arming until a configured range finder has a backend. AP-Review's stale default
is answered, as the check reads both values each time.

Cost: a flow copter with a clearance of 0.15 m or more and nothing stored does
not arm until FLOW_ALT_MIN is set. A 0 from a script or a parameter upload is
still not saved while nothing is stored, as in the 2026-12-10 version.

`OpticalFlowFocusAlt` passes, and fails without the check. 19 of 19 flow tests
pass, and 25 of 25 on #34380 restacked. The high landings were not rerun: they
used the same 0.15 m. `/pr-review` not run. Not flown.
