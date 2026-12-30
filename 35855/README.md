# PR #35855 - time Scheduler::delay() in 32-bit microseconds

Analysis archive for [ArduPilot/ardupilot#35855](https://github.com/ArduPilot/ardupilot/pull/35855).

**2026-12-27:** merged as `7f82964b0a`, and gone from #32995.

**2026-12-25:** opened at `f844dfd305` (branch `pr-chibios-delay-32bit` on
andyp1per), one commit on master `d3f00198f6`. The same change is #143
`929798d38f` in #32995. AP-Review: ACCEPT, with one note that needs no change:
with a 16-bit timer `delay()` no longer refreshes the clock behind `millis()`,
which matters only if nothing else reads it for 65.5 ms. CI green. No human
review yet.

It takes a 64-bit division out of each pass of the 1 ms loop. `delay()` takes
a `uint16_t` of ms, at most 65.5 s, well inside the 71 minute wrap.

## Measured

- TBS_LUCID_H7 at 480 MHz, copies of both loops side by side from 1 to 500 ms:
  no consistent difference in how long they last. The loop test costs 116-117
  cycles against 129-131. At about 3000 passes a second that is under 0.01% of
  the CPU, so on STM32 this is a tidy-up.
- RP2350 (#32995), where `delay()` made 85% of the 64-bit divisions: they fall
  from 1.12% to 0.39% of core 0's busy time.
- Flash -16 bytes on MatekH743, MatekF405, TBS_LUCID_H7 and MatekL431-Periph.

## Reproduce

The same build as `../35852/`: the "D" lines that `../35852/tools/ab.py`
reads.
