# EK3_GLITCH_RAD 0: deweighting a failed GPS sample, A/B over the corpus

2026-12-23. The result is in `../../README.md`, "Radius 0: deweighting a
failed sample". The log lists are not here: their paths name people.

- `prototype.patch`: the arms, as raw `EK3_OPTIONS` bits, on SFD topup20
  (`21238bbc`, the high-g option at bit 8); it also applies in substance to
  alpha3-auto-acro `8ffdd328b5` (bit 4). Bits 16, 17 and 18 deweight a
  failed GPS velocity, position and height by the root of its test ratio
  (#35463's scaling), 19 stands that down while the IMU data is found bad,
  20 uses the ratio itself, 21 deweights only the samples the high-g
  widening is open for. Off, Replay's output is stock's. It prints each
  failed sample, the IMU's velocity and the GPS samples. Not for flight.
- `run.py OUT ARMS JOBS LIST...`: replays each log on each arm. A list line
  is `sfd` or `rp`, a tab and the log's path; `Replay.sfd` and `Replay.rp`
  sit beside the script, `LOG_ANALYZE` names the log-analyze skill's
  directory and `G0_RAD` sets the radius.
- `pick.py`: the logs with a failed GPS sample, from the `full` arm in
  `ab/`, into `l.hit`; only those can differ between the arms.
- `score.py`, `dedup.py`, `tab.py`: score, drop copies of a log, tabulate.
  Run them in that order beside `ab/` (radius 0) and `ab25/` (radius 25,
  arms `full` and `full8`).
