# The bad IMU test at radius 25 with the option on

2026-12-23. The result is in `../../README.md`, "Superseded 2026-12-23:
the widening hides the evidence". Set `G0_DIR` to the working directory of
`../glitch0_20261223/`, which holds the log lists and `dd.py` (`dedup.py`
there).

- `prototype.patch`: that directory's prototype plus `XB` (the test's two
  errors), `XV` (each velocity check), `G25_SCALE` (the test's threshold
  scaled by an environment variable) and two raw `EK3_OPTIONS` bits: 22, a
  sample only the widening lets in does not correct the vertical velocity;
  23, the test's 2 sigma step while the widening is open. On SFD topup20.
- `nudge.py`: the threshold sweep on log 3.
- `corpus.py JOBS SECONDS`: each affected log off, on and on with bit 23,
  keeping partial results. `onsets.py` counts detections and GPS lockouts.
- `sweep.py`: what they share.
