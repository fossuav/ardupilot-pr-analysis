# PR #33879 - FFT notch tune: persist the tracking mode and name the notch used

## Status (one line)

Open upstream since 2026-07-29, head `fc86a44d6a` (2026-09-29), still
merging cleanly with master on 2026-12-14. AP-Review accepted it on
2026-11-02 at that head; no human review. The SFD beta carries it. No
measured analysis is recorded here beyond the PR's SITL check; this entry
exists so the archive covers every PR the SFD beta carries.

## What it does

From the PR: `save_params()` left the tracking mode out, and `save()` does
not store a value equal to its default, so the tuned notch relied on the
mode's default never moving. It did move: the pre-4.2 fixed notch
conversion made INS_HNTC2_MODE default to 0 while HNTC2 was disabled and 1
once enabled (fixed separately in #33878).
`setup_throttle_gyro_harmonic_notch()` takes the first notch in throttle
mode, not necessarily the first notch, and the tune did not say which notch
it set; it now reports it ("FFT: Notch 2 freq 148.8Hz ref 0.39 selected",
shortened from "frequency" to stay inside MAVLink's 50 characters).

It pairs with #34251, merged into 4.7 on 2026-11-24, which stops seeding
the INS_HNTC2 defaults; this one forces the tuned values into storage so
they survive a default change.

## Evidence

From the PR description (tier 2): GyroFFTAverage passes. In SITL with
INS_HNTCH_MODE 0 supplied as a default, the tune moves to notch 2 and
stores INS_HNTC2_MODE 1; with only the tracking-mode save removed,
INS_HNTC2_MODE is absent from storage. INS_HNTCH_MODE stays out of storage
in both, so the forced save is limited to the notch the tune configured.

## Open

`save_params()` still writes `_enable` with a plain `save()`, the same
latent issue if a board's defaults.parm sets INS_HNTCH_ENABLE 1; left for a
separate change.
