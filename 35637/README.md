# PR 35637: AP_NavEKF3: optionally deweight GPS velocity in manoeuvres

https://github.com/ArduPilot/ardupilot/pull/35637, opened 2026-12-11 from
andyp1per `ekf3-gps-manoeuvre-deweight` at `f95e0e7e35` on master
`5e0714da7e`, ready for review. Two commits: `AP_DAL: tell the EKF when an
accelerometer clipped` (RISI bit 5; bit 4 stays retired, it was `low_drift`
in April 2026) and `AP_NavEKF3: optionally deweight GPS velocity in
manoeuvres` (`EK3_OPTIONS` bit 4). Not flown with the option on. 724 bytes
of flash on MatekH743. Pre-fold history: local branch
`pre-squash/ekf3-gps-manoeuvre-deweight-20261211`.

## Final design (after three review rounds, 2026-12-11)

The extra GPS velocity standard deviation is the error a receiver lagging the
motion by a first-order 0.6 s time constant would show, a leaky sum of the
IMU's delta velocities (`e = e(1 - dt/0.6) + dv`), less 1 m/s, capped at
5 m/s, horizontal and vertical separately. Added after the vertical aliasing
check, only to GPS velocity observations and not when another source supplies
the other axes, not while a reported clip (the active accel or its failover
target) is within 3 s (five time constants), and not while `badIMUdata`.
Reported GPS innovation variances include it.

Designs tried and dropped on the way, all on the replays below:
- a 4 g gate on accNavMag (the user's first choice): never fires;
- noise proportional to accNavMag, gated or not, with or without a hold:
  switches off as the pull ends, worst figure 1.39-1.80;
- the EKF's own velocity change over 0.5 s (first PR head `c95825bd57`):
  0.34 on the worst figure, but a GPS correction deweights itself and an IMU
  fault widens its own checks (round-one must-fix);
- IMU velocity change over a 0.5 s window with a 2 s time limit: the limit
  cut the deweighting at the peak of back-to-back figures (1.73).

## The problem

On the RP2350 Copter quad (u-blox M10, `GPS_NAVFILTER` 8, Airborne <4g),
AutoAcro's figures of 2026-12-11 (logs 29-32, `../32995/` and the alpha3
HISTORY.md) showed the GPS velocity lagging the EKF in every pull. In log 30's
float loop (6.4 g peak specific force) the velocity test ratio reached 1.62 and
tripped the applet's EKF/GPS watch over the top of the loop.

## Analysis (2026-12-11)

Replay (`--ekf-single`, alpha3 `06b958c3e6`'s EKF) reproduces log 30 to
7e-5 m/s velocity, 5e-5 m position and the logged resolution of innovations,
with identical test ratios. For the analysis Replay was made to log the EKF on
every update (a local change to `AP_DAL::handle_message`, not committed);
flight logs log it at 10 Hz on this quad.

`tools/gps_g.py` compares each GPS velocity sample with the replayed EKF at the
sample time less 0.12 s, binned by EKF3's own accNavMag (rebuilt from the EKF
velocity, 0.05/0.95 low-pass on a 100 Hz grid):

| accNavMag | n | median error | p90 |
|---|---|---|---|
| 0-1 g | 5751 | 0.20 m/s | 0.70 |
| 1-2 g | 219 | 1.07 | 2.77 |
| 2-3 g | 19 | 4.50 | 9.61 |
| 3-4 g | 10 | 6.76 | 12.43 |

- At equal acceleration, level and steep or inverted attitudes give the same
  error (3-5 g: 6.85 against 6.68 m/s), so it is not the antenna.
- Best-fit lag: 0.10-0.13 s below 1 g, 0.19-0.45 s in the figures, with 12-18
  satellites tracked throughout. Least squares above 1 g: error = acceleration
  x 0.158 s.
- Peak accNavMag in the figures was 3.6-4.0 g (unfiltered 4.8-5.5 g, specific
  force 5.6-6.4 g). A 4 g gate on accNavMag never fires.
- The error outlasts the acceleration: in log 30's pull it stays above 10 m/s
  for 0.5 s after accNavMag falls below 1 g, and the test ratio peaks then.

## Replay A/B (`tools/ab.py`)

Variants, all with `--parm EK3_OPTIONS=16`, logs 29-32:

| Variant | Log 30 SV (1.22, 1.62) | Logs 31-32 SV | Log 30 glitching | Log 29 max dV |
|---|---|---|---|---|
| baseline | 1.22 1.62 | 0.28-0.53 | 14.18 s | - |
| accNavMag > 4 g, 0.16 s x accel | identical to baseline | identical | 14.18 s | 0 |
| no gate, 0.16 s x accel | 0.38 1.39 | 0.09-0.31 | 6.18 s | 0.52 m/s |
| 1 g gate, 0.16-0.32 s x accel, hold 0-0.5 s | 0.35-0.38 1.78-1.80 | 0.12-0.39 | 6.18 s | 0.49-0.52 |
| velocity change over 0.4-0.6 s (scratch) | 0.10-0.35 0.31-0.38 | 0.03-0.36 | 6.18 s | 0.58-0.62 |
| the branch, cap 5 m/s | 0.34 0.34 | 0.06-0.15 | 6.18 s | 0.60 |

- Option off on the branch: all 1.3 million replayed EKF messages of the four
  logs byte-identical to the baseline replay.
- EKF velocity against the GPS shifted by each figure's best-fit lag (a truth
  proxy): 2.94 m/s rms baseline, 2.98 with the branch.
- Log 29 (Loiter) with the branch: velocity moved 0.15 m/s median, 0.57 p99,
  0.60 max while moving; agreement with GPS below 0.5 g unchanged (median
  0.215 m/s either way).
- Caps 5, 10, 20 and 50 m/s give the same figure ratios but for log 30's first
  figure (0.34 at 5, 0.17 at 10+); 5 keeps the most GPS authority.
- Log 30's 6.18 s of glitching and both height steps remain with every
  variant: gpsAccuracyGood also needs the receiver's reported speed accuracy,
  low-passed and peak-held with a 10 s decay, under 1.5 m/s, and it reported
  2.4 m/s. That moves GPS height to the baro (the ARCH-30/31 candidates).

## Final results (`f95e0e7e35`, replayed on alpha3's EKF)

| | Option off | Option on |
|---|---|---|
| EKF output against the flight's replay | byte-identical (1.3M messages) | - |
| XKF4.SV, peak in each of ten figures | 0.28-1.62 | 0.07-0.49 |
| EKF vs GPS at best-fit lag, rms in the figures | 2.94 m/s | 2.95 m/s |
| Loiter velocity change (log 29) | - | 0.12 median, 0.52 p99, 0.57 max m/s |
| Peak position ratio | 0.55 | 0.58 |
| Log 30 time flagged glitching | 14.18 s | 6.18 s |
| Attitude difference in the figures | - | up to 3.3 deg |

With `EK3_SRC1_POSZ` 1 (baro) the aliasing check fired once, at the same
instant (log 32, 173.0 s), with the option off and on; worst figure 1.68 ->
0.55. Time constant 0.5 s left the worst figure at 0.82, 0.7 s at 0.40.

## SITL fault tests (`tools/imufault.py`, `tools/imuclip.py`)

Copter SITL instance 1, hover at 20 m in GUIDED, step `SIM_ACC1_BIAS_X`:

| Bias | Lane switch, off | Lane switch, on | Lane 0 peak SV off / on |
|---|---|---|---|
| 2 m/s/s | 1.39 s | 1.36 s | 0.83 / 0.95 |
| 5 m/s/s | 0.58 s | 0.58 s | 4.93 / 3.05 |
| 10 m/s/s | 0.36 s | 0.77 s | 6.11 / 3.03 |
| 20 m/s/s | 0.36 s | 0.76 s | 2.84 / 2.83 |

No failsafe or mode change in any run. A 160 m/s/s bias for 1 s with
`LOG_REPLAY` 1 set the RISI clip bit in 4401 frames (835.0-846.0 s, VIBE Clip
11003); replayed with a trace, the deweighting was held off from 835.11 s to
848.92 s while lane 0's lag estimate read 11 m/s, then resumed.

## Not covered

- Flight with the option on. Other receivers and dynamic models: the time
  constant and the 1 m/s floor come from one M10 on one airframe.

## Other checks

- `test.Copter.Replay` passes on the final code; `check_branch_conventions.py`
  passes; SITL and MatekH743 build with no warnings, and the first commit
  builds on its own.
- Found in review, not this PR: the `EK3_GLITCH_RAD <= 0` path scales
  `varInnovVelPos` by the test ratio, but the fusion recomputes it as
  `P + R_OBS` before the gain, so that path never bounds the update (and the
  EKF3 playbook's account of it is wrong).
