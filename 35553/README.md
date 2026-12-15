# 35553 - AP_Filesystem: report a failed read as an error, not the end of the file

PR: https://github.com/ArduPilot/ardupilot/pull/35553 (branch `apfs-read-error`)

**Merged 2026-12-15 00:12 UTC** at head `1e99891943` (merge `279c4318f6`); #35513
was rebased onto master the same day and no longer carries it.

Split out of #35513, which keeps the first commit until this merges. The
second commit came from a cold Codex read of the first: `feof()` was mapped
to `apfs_ferror()`, `clearerr()` left end-of-file set, and a zero-length
read set it. `fgets()` still cannot tell end of file from an error
(`AP_Filesystem::fgets()` returns false for both); nothing in scripting
calls it. SITL uses the same shim: Rover ScriptingMAVLink, Copter
ScriptParamRegistration and ScriptingFlipMode pass; the read-error path
itself needs a failing SD card. `pr_body.md` is the description as opened.
