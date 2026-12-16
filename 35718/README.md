# PR #35718 - Lua bindings: copy a result before giving the object's semaphore (AP_Scripting generator)

Opened 2026-12-16 from `andyp1per:pr-scripting-copy-result`. Branch off
master `209b64a354`, one commit
`d6428c5795` (2026-12-16: `d9f5ba8094` with its `amend!` and `fixup!`
folded in, tree identical; backup `pre-squash/pr-scripting-copy-result-20261216`).
It was the first commit of `pending-fft-scripting` until that was cut
down.

## Status (one line)

2026-12-16: reviewed with the spectrum binding (COMMENT); Andy chose to
copy only where the object has a semaphore, which took it from 96 to 32
bytes; a quick review (Codex cold read) asked for the other semaphore
kinds to be tested, done. Folded into one commit: APPROVE. Opened as
#35718 at `d6428c5795`, ready for review; CI and the review bot not yet
seen.

## What it does

A generated binding bound an enum or userdata result to a const
reference and pushed it to Lua after giving the object's semaphore, so
a getter returning a reference to guarded state (`AP_AHRS::get_gyro()`)
raced its writer. For an object with any kind of semaphore the binding
now copies the result while the semaphore is held; bindings for objects
without one are unchanged.

## Evidence

- Generator tests: copy inside the semaphore for a userdata and an enum
  result (fails on master), for a semaphore pointer and the scheduler's
  semaphore (fails if only a plain semaphore copies), and a reference
  with no semaphore (fails if every binding copies). 9 tests pass.
- MatekH743 copter: +32 bytes (+96 when every binding copied).

## Review

| Finding | Disposition |
|---|---|
| Test as several index() calls; no enum case | One assertIn per case, enum fixture |
| Copy every binding, or only those with a semaphore | Only with a semaphore (Andy) |
| Message: flash and why the push stays outside the semaphore | "32 bytes of flash"; a push can run the collector or raise a Lua error |
| Only a plain semaphore tested (Codex) | Semaphore pointer and scheduler semaphore tested |
| A copy needs a copy constructor where assignment did not (Codex) | Declined: every bound userdata type is copyable, and every generated binding builds |

Pre-existing in the generator, found by the cold read, not changed
here: `ahrs:get_accel()` reads INS state its semaphore does not guard;
`gps:location()` and similar bindings declare no semaphore; a singleton
`semaphore-pointer` maps to the scheduler semaphore; string results
copy only the pointer; an `enum class` result does not convert for
`lua_pushinteger`; a literal before an output argument misnumbers it;
very many `'Ref` outputs can skip the stack check.

## PR body

[PR_BODY.md](PR_BODY.md), as posted.
