# EKF3 covariance prediction computed for the structure of F

Opened 2026-12-04 as https://github.com/ArduPilot/ardupilot/pull/35550 at
`c7661045c6`. Branch `ekf3-covpred-structured`
(pushed to andyp1per at `c7661045c6`, 2026-12-04), three commits on upstream master
e87d40e0f3 after the pre-submission review was squashed in (2026-12-04
20:41, backup `pre-squash/ekf3-covpred-structured-20261204-2041`):

- `77db946cd4` AP_NavEKF3: compute the covariance prediction for the
  structure of F (was `96a5236f88`)
- `054765370a` AP_NavEKF3: test the covariance prediction against the
  process model (was `f2ff0e115d`)
- `c7661045c6` AP_HAL_ChibiOS: keep the EKF3 covariance prediction in RAM
  on H730 (new, from the review)

State 2026-12-05: CI 112 of 112 checks pass at `c7661045c6`. AP-Review
ACCEPT at `c7661045c6` (2026-12-04 21:44): matches the old code to
rounding, the unit test catches seeded errors; it did not re-run Replay,
the autotests or the bench timing. Size bot: -20,120 B on Durandal and
MatekH743-bdshot, -20,104 MambaH743v4, -14,508 KakuteF7, -14,488
Pixhawk1-1M, about -21,240 disco. No human review yet. timtuxworth
(2026-12-04 23:33) suggested "a couple of renode tests"; Andy asked what
renode would cover beyond the existing tests (23:49); no answer yet.

**2026-12-05, flown:** the Copter quad flew alpha2 `8d7e3988` (RP2350,
#32995) with this PR's two `AP_NavEKF3` commits, patch-identical to
`c7661045c6`: two flights in Acro and Loiter, its logs 18 and 19
(`STAT_BOOTCNT` 60 and 63), single precision EKF, GPS and compass. Replay
built with `--ekf-single`, with and without the two commits, differs on
both flights by at most 2.9 mm in position, 1.3 mm/s in velocity and 0.01
in any angle or test ratio, over 24,932 and 26,934 `XKF1`-`XKF4` records.
The flight's two EKF velocity failsafes, from the receiver's speed
accuracy in hard Acro, come at the same times in both builds. Free heap in
flight was 15.7 KB above the quad's 2026-11-07 flight, in line with the
bench's 15.4 KB, but the build changed in other ways too, so the PR quotes
the bench figure. Detail in `../32995/bench-2026-12-05.md`, sections 1
and 3. Added to the PR description's testing section, with a
three-sentence comment
(https://github.com/ArduPilot/ardupilot/pull/35550#issuecomment-7444331465),
as a description edit notifies no one and timtuxworth's "such critical
code" point is still open.

**2026-12-11, flown:** alpha3 carries the two commits as `7d52711632` and
`630c64ff97`, patch-identical to alpha2's `ccc57d4bfd` and `c2283155c1`,
which the 2026-12-05 note ties to `c7661045c6`. The same quad flew it
four times (logs 29-32, `STAT_BOOTCNT` 98, 99, 102, 103), three with
AutoAcro figures at up to 6.1 g: EKF against GPS -0.05 to -0.13 m/s mean,
no IMU clips. Log 30's "GPS Glitch" came from a velocity test ratio of
up to 1.62 as the GPS lagged a 6 g pull by about 0.5 s, where the
2026-12-05 Replay put this PR's effect on any test ratio at 0.01 or
less. The EKF height steps after it, 5.0 m and 12.7 m, come from EKF3's
choice of height source and its baro offset filter, which this PR does
not touch: replaying `calcFiltBaroOffset` alone on the logged baro
reproduces the first step to 0.1 m (the RP2350 repository's
`Tools/RP2350/HISTORY.md`, 2026-12-11). That rests on the source, the
replayed filter and the earlier Replay; Replay with and without this PR
has not been run on these logs.

**2026-12-22, flown:** `alpha3-auto-acro` `a86e4919d7` carries the head
`c7661045c6`, all three commits patch-identical. Log 52 of 2026-12-22
(`STAT_BOOTCNT` 54, Raspberry Pi's R4 in the RP2350 quad): EKF against GPS
-0.08 m/s mean, AutoAcro figures to 6.2 g. Its "GPS Glitch" at the
Immelmann's end stepped the EKF height -4.7 m, and replaying
`calcFiltBaroOffset` on the logged baro gives a reset to 21.6 m where the
EKF went to 20.4 (`Tools/RP2350/HISTORY.md`, 2026-12-22, afternoon): EKF3's
baro offset filter again, which this PR does not touch. Not replayed with
and without it.

Drafts: `commit-msg-*-draft.txt` (as committed) and
`pr-description-draft.md`. Replay A/B re-run at the reviewed head
(`5cdbd3f87c`, tree identical to `c7661045c6`): zero difference in every
field on all eight logs with the double EKF.

It supersedes tpwrules' #34740 ("loopify CovariancePrediction", open
since 2026-10-13, bit-exact, -7,284 B on CubeOrange), which edits the
same block and says a generator redesign to go further "is being
planned". By Andy's decision (2026-12-04) this opens as superseding it.

The RP2350 port carries the same two commits plus a registry entry on
`rp2350-ekf3-covpred` (local, `14424b2db3`, off alpha2 361c33d0ee).
It came from Eben Upton's `ebenupton/rp2350-sram-footprint` (based on
alpha2 361c33d0ee), which rewrites SRAM-resident functions to return about
22.9 KB to the heap, 19.1 KB of it CovariancePrediction run as bytecode from
flash. Andy said on 2026-12-04 the freed heap is for Lua scripting, so its
trades are judged by scripting heap bought against core 0 cost: Lua runs on
core 0 from XIP and competes for the same 16 KB cache, and bench tests of it
run with a script loaded (`SCR_ENABLE` 1), reporting MEMINFO free heap
beside core 0 load.

## What it does

`CovariancePrediction` expanded nextP = F*P*F' + G*Q*G' into ~500
generated statements (18-22 KB of code). Only rows 0..9 of F differ from
the identity, and each row has at most 8 non-zero entries, so the branch
computes M = F*P for those rows, then the 10x10 upper triangle of M*F',
plus G*Q*G' from the same coefficients, and copies the rest. The 49
coefficients of F still come from `derivation/generate_1.py`, which now
asserts the structure the code relies on and emits only F.

## Key findings

Flash, `size_compare_branches.py` against e87d40e0f3. At f2ff0e115d,
with the new file built at -Os (see "Review, 2026-12-04"), copter and
plane identical:

| board | delta |
|---|---|
| CubeOrange | -20,168 B |
| MatekH743 | -20,168 B |
| MatekF405 | -14,512 B |

At `5cdbd3f87c` (review fixes, new file at O2 like the rest of EKF3),
copter: CubeOrange and MatekH743 -20,120 B, MatekF405 -14,504 B.

Bench timing at -Os (superseded below by the O2 build; numbers kept as
taken). DWT cycle counter around `CovariancePrediction` inside
`chSysLock()` (a `micros()` window counted preemption by the IMU thread
and gave nonsense: 70 against 118 us for a change measured below at
30 against 35 us). "Block" is the code this change replaces. Means over
~800-1000 calls per 10 s window, stable to well under 1% between
windows. Raw outputs in `data/`.

| board | EKF | lim | master block / total | branch block / total | extra per call | extra CPU |
|---|---|---|---|---|---|---|
| TBS_LUCID_H7, 480 MHz | double | 15 | 14,200 / 30,450 | 16,700 / 32,530 | ~4.3 us | ~0.04% at 80 Hz |
| SpeedyBeeF405AIO, 168 MHz | single | 15 | 6,026 / 25,172 | 9,944 / 28,902 | ~22 us | ~0.18% at 80 Hz |
| RPI_UAVFC (RP2350), 200 MHz | single | 21 | 6,800 / 20,560 | 10,570 / 24,250 | ~18.5 us | ~0.18% of core0 at 100 Hz |

H7 and F405 at e87d40e0f3 against `f2ff0e115d`; RP2350 at alpha2
361c33d0ee against `14424b2db3`, SCR_ENABLE 0. The bench has no GPS, so
stateIndexLim stays at 15 on the ST boards; the RP2350 quad has its
compass states on.

Bench timing at O2, branch `5cdbd3f87c` (RP2350: `rp2350-ekf3-covpred`
with the same fixups, `b8c536c117`), each against master timed in the
same session, 2026-12-04 evening:

| board | lim | master block / total | branch block / total | extra per call | extra CPU |
|---|---|---|---|---|---|
| TBS_LUCID_H7, double | 15 | 14,493 / 33,360 | 15,209 / 33,596 | 0.5-1.5 us | ~0.01% at 80 Hz |
| SpeedyBeeF405AIO, single | 15 | 6,026 / 26,922 | 8,471 / 29,195 | ~13.5 us | ~0.11% at 80 Hz |
| RPI_UAVFC (RP2350), single | 21 | 6,800 / 20,560 | 9,639 / 23,378 | ~14.1 us | ~0.14% of core0 at 100 Hz |

The same master binaries gave different totals in the morning and the
evening (H7 30,450 against 33,360, F405 25,172 against 26,922) while the
block stayed put: the rest of the function depends on cache layout (H7)
and on the filter's state, such as the position variance limit that
engages after long without GPS. Compare within a session only. On the
H7 the difference left is about the size of those layout effects.

RP2350 free heap (MEMINFO freemem32, same builds): alpha2 147,936 B,
branch 163,424 B (+15,488), Eben's bytecode 167,104 B (+19,168); branch
at O2 163,360 B (+15,424). The
branch keeps both functions in SRAM (3.6 KB against 19.1 KB).

Replay A/B (master against branch, outputs XKF1-4 and the XKV1/2
variances of every core, matched record by record):

- Double precision (SITL default): zero difference in every logged
  field on seven real-flight logs (O4-94, l200, log18, log5, log66, log7,
  throw13) and one SITL Plane wind log. Not bit-exact internally - the
  sums are ordered differently - but nothing reaches the float log.
  That held on these eight logs only: across 1,051 it reaches 225 of
  them in the last bits ("Fleet Replay, 2026-12-07" below).
- Single precision (`--ekf-single`): branch-against-master differences
  are the size of master's own double-against-single differences, e.g.
  O4-94 PD 0.00047 against 0.00059 m, log5 PD 3.8e-6 against 2.7e-5 m.
  log18, log7 and throw13 single runs, and drone5 and log280 in both,
  produced output pymavlink could not parse (bad header / FMT length) and
  are not counted.

Unit test (`tests/test_covariance_prediction.cpp`): 2000 random cases
over stateIndexLim 9, 12, 15, 21, 23 and the quaternion-only path,
against F and G taken by central differences of an independent
re-implementation of the process model. Passes in double (tolerance
1e-9 relative) and `--ekf-single` (1e-5). Flipping the sign of one
generated coefficient (F[5][2]) fails it.

Generator: with sympy 1.9 pinned, the unmodified `generate_1.py`
reproduces the checked-in generated code 523/523 statements, so the
emitted F is the same derivation.

Autotests (SITL, double): 20 of 21 EKF-related Copter and Plane tests
pass, including Copter.Replay and Plane.Replay. Plane.CompassLearnInFlight
fails on both: 12/30 on master, 13/30 on the branch.

## Measured and rejected

| change | argument for | measured |
|---|---|---|
| Eben's bytecode interpreter for the generated block (ebenupton/rp2350-sram-footprint, 7409cc1b0b + 0bb200ab60) | bit-exact, 5.6 KB, frees 3.7 KB more RP2350 heap than this | RP2350, from flash as his branch runs it: block 79,750 cycles (11.7x), whole function 98,630 (4.8x), +390 us per call, ~3.9% of core0. Emulated instructions only 7.2x: the rest is XIP. His notes estimated 9,000 -> 35,000 |
| Splitting each 7-term sum into two chains to break the FMA dependency | M7 dual issue should overlap the two chains | H7: 16,800 against 16,700 cycles, no gain; reverted |
| Keeping the generated expansion, loopifying the regular parts (#34740) | bit-exact | -7,284 B on CubeOrange against -20,168 B here |

## Review, 2026-12-04 (pre-submission, at f2ff0e115d)

Full /pr-review: four Claude reviewers (C++, generator, unit test, whole
diff) and three Codex cold reads. Verdict COMMENT, no blockers. Fixed
in fixups and `5cdbd3f87c`:

- The new file missed EKF3's `#pragma GCC optimize("O2")`, which lives in
  AP_NavEKF3_core.h, so it built at the boards' -Os. Every timing above
  the O2 table measured that. O2: 12-14% fewer instructions (emulated),
  +48 B on H7, +8 B on F4.
- SPRacingH7RF (the only H730 board) copies EKF3 into DTCM by file name;
  the new file was not listed and would have run from external flash.
  Checked in the map: now at 0x20017540 in .ramdata. That board's copter
  build does not link on master either: `.fastramfunc` overflows
  `instram` by 140 B with gcc 10.2.1, nothing to do with this change.
- generate_1.py: removing `P` broke the commented-out observation
  generators (NameError); restored. `var_u` and its symbols removed as
  unused. The generator now checks F uses only q, delAng and delVel, and
  no longer asserts the quaternion rows' unit diagonal, which the C++
  does not rely on. Regenerated block identical; an uncommented
  declination generator runs again.
- Comments: provenance pointer restored, a history sentence removed,
  "copy lower half in nextP" (wrong before, misleading now) fixed,
  stateIndexLim range and no-alias stated, `quatOnly` renamed
  `quatCovResetOnly`.

Not changed, with reasons:

- Test file licence header: 4 of 77 upstream test files carry one.
- Single precision is not run by CI's unit tests: same code on ftype,
  logic errors are caught in double; noted in the PR.
- #34740's copy skip (rows 10+ not copied P -> nextP -> P): left out by
  Andy's decision, to keep the PR to the covariance computation; it
  composes and can follow on its own. Estimated 100-500 cycles, not
  measured.

Test agent's mutation run: 21 of 23 planted bugs caught in both
precisions; the two missed (reading P's lower triangle, a stray write
inside nextP) are harmless while P is exactly symmetric, and ASAN catches
an out-of-bounds write. C++ agent: same accuracy as master against a
long-double reference over 4000 cases at every stateIndexLim; stack
1,712 B against master's 2,080 B on CubeOrange.

## Fleet Replay, 2026-12-07 (tier 1b)

Every log on the test-log drive and in the support archive that carries
Replay data, 1,054 once copies were dropped, was replayed through master
`e87d40e0f3` and `c7661045c6`, each built in double and with
`--ekf-single`, using `replay_fleet.py` (the log-analyze skill). 1,051
replay in double on both builds and 1,049 in single; the rest abort or log
no EKF on both builds alike. The logs total 75 h: 1,018 Copter and 33 Plane,
ArduPilot 4.2 to 4.8-dev, from our own test vehicles and support cases.
Compared were the replayed cores' XKF1 and XKF5 rows and the EKF3 messages
Replay printed. The sweep keeps no XKF2-4 or XKV rows.

- Double: 825 of 1,051 logs are bit-identical. The other 225 differ by at
  most 1.2e-7 of a field's range (median 2.4e-11): at most 2 mm of
  position, 8e-6 m/s of velocity, and no difference in attitude. The
  exception is one Plane log with an EKF lane-switch storm (over 10,000
  EKF3 messages). It switches lanes at different times on the two builds,
  as it also does between double and single on master.
- Single: the PR moves each log's estimate less than master's own change
  from double to single. Per log, the worst position difference has a
  median of 0.15 mm against 0.26 mm and a p95 of 0.18 m against 0.27 m.
  On two flow-only flights, flow aiding stopped and restarted once fewer
  with the PR, which offsets the unobservable position by 377 m and
  460 m. The one with GPS has an unchanged p95 velocity error.
- Against GPS (805 logs, 1,488 lanes): the PR in single changes the p95
  horizontal velocity error by more than 0.05 m/s on 10 lanes, 7 worse
  and 3 better. Of the summed +12 m/s (out of 7,016), +17 comes from the
  lane-switching Plane log. Master's own change from double to single
  also moves 10 lanes, but by far more (+753 m/s summed): one lane
  diverges to a 700 m/s p95, and the PR's single build reproduces it.
  The largest change outside the Plane log is +0.58 m/s on one lane.
  There the PR's single replay equals the double replay, and it is
  master's single replay that differs.

Correction: "nothing reaches the float log" (Key findings) and the PR
description's "never reaches the logs" held on the eight logs measured,
not across the fleet. The description's Summary sentence and its first
Testing paragraph were edited to the fleet numbers on 2026-12-07, with a
comment giving the same
(https://github.com/ArduPilot/ardupilot/pull/35550#issuecomment-7478377109).
Per-log results with the log names are in the private analysis repo;
scripts in `tools/replay/fleet/`.

## Instruction counts (emulated, Unicorn, stateIndexLim 21)

| target | generated | this branch | bytecode |
|---|---|---|---|
| RP2350 (M33, float) | 4,349 | 5,954 | 31,288 |
| F4 (M4, float) | 4,177 | 6,815 | - |
| H7 (M7 double, modelled as A15 Thumb) | 5,100 | 6,792 | - |

Those are the -Os builds. At O2 (review C++ agent, in-tree objects):
CubeOrange 5,968 at lim 21 (4,804 at 15), F405 5,911 (4,741 at 15).

The F405 cycle ratio (1.65x) follows its instruction ratio (1.63x); the
H7 dual-issues the loops far better than the counts suggest.

## Files

- `tools/timing/apply_timing2.py` - temporary DWT + chSysLock
  instrumentation, applied to a checkout before building (not for merge);
  `apply_timing3.py` the same with the bytecode branch's block start.
- `tools/bench/` - flash-and-listen, MEMINFO and parameter dump through
  the 32995 bridge; `flashid.py` reads the flashed app over SWD.
- `tools/replay/compare_replay.py` - record-by-record comparison of two
  Replay outputs.
- `tools/emulation/` - the Unicorn instruction counter.
- `data/` - STATUSTEXT and MEMINFO captures from the three boards.
- Kept beside this README but not committed: parameter backups of the
  three bench boards and the RP2350's original 72047fff image read back
  from its flash.

## Reproduce

Timing: `python3 tools/timing/apply_timing2.py <checkout>`, build the
board, flash, and read the "CP total ... block ..." STATUSTEXT every
10 s (the link needs a GCS heartbeat). Restore the file afterwards.

Replay: build Replay at both commits (and with `--ekf-single`), run each
log through both, and `compare_replay.py A.bin B.bin`; cores logged by
Replay are C >= 100.

Fleet Replay: `tools/replay/fleet/build_bins.sh` builds the four Replay
binaries; `make_list.py` lists the cached logs once each; run
`replay_fleet.py run <bin> all.txt out/<name>` for master-double,
pr-double, master-single and pr-single; then `sweep_compare.py out`,
`double_final.py out <log to set aside>` and `gps_quality.py out`.
