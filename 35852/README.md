# PR #35852 - signal the rate thread after unlocking the buffer

Analysis archive for [ArduPilot/ardupilot#35852](https://github.com/ArduPilot/ardupilot/pull/35852).

**2026-12-29:** merged as `74dd72ad9f`, and gone from #32995.

**2026-12-25:** opened at `c159791ef8` (branch `pr-ins-rate-signal-unlocked`
on andyp1per), one commit on master `d3f00198f6`. The same change is #141
`e4ac9d22d9` in #32995, which drops it when it rebases past this merge.
AP-Review: ACCEPT, no problems; its five rate-thread autotests pass the same
with and without it. CI green. No human review yet. Bench only, not flown as
this PR.

`push_next_gyro_sample()` signalled the rate thread while holding the mutex
that thread needs. It woke, blocked, and handed back through priority
inheritance: an extra pair of context switches for each sample.

## Measured

TBS_LUCID_H7 (STM32H743, 480 MHz, two ICM-42688), disarmed, `FSTRATE_ENABLE`
3. One build swaps the two orders every 2 s, so both see the same cache
layout and load.

| | Before | After |
|---|---|---|
| Context switches per sample, 4 kHz | 15.3 | 13.3 |
| Context switches per sample, 2 kHz | 28.0 | 26.1 |
| Push starting to sample held, mean, 4 kHz | 2835 cycles (5.9 us) | 2504 (5.2 us) |
| Worst of 161,000 samples, 4 kHz | 10228 cycles | 9497 |
| Push starting to sample held, mean, 2 kHz | 2874 cycles | 2552 |
| Woken to an empty buffer, 4 kHz | 68 | 81 |

Context switches are for the whole system. Flash is unchanged on MatekH743,
MatekF405 and TBS_LUCID_H7.

**A trap in this measurement.** The first run showed worst cases of about
95,000 cycles with the new order. They came from the test: its timestamp was
written after the unlock, so a reader could take a sample ahead of its stamp.
Stamped before the lock (`instr_restamp.py`) they are gone.

## Reproduce

In a checkout of `d3f00198f6`, run `tools/instr_gyro_delay.py` then
`tools/instr_restamp.py`, configure TBS_LUCID_H7 with `--enable-stats` and
build Copter. `tools/st.py` prints the latency rows. The context switch rows
come from `tools/ab.py setup div` on a build without the second patch. Both
use `tools/lu.py`, which has the board's port in it, and change
`SERIAL7_PROTOCOL` and `FSTRATE_*`: back up the settings first.
