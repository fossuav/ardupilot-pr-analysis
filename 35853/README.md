# PR #35853 - null-check the DMA handle when sending DShot

Analysis archive for [ArduPilot/ardupilot#35853](https://github.com/ArduPilot/ardupilot/pull/35853).

**2026-12-25:** opened at `3d4a2fb3cd` (branch `pr-rcout-dshot-null-dma` on
andyp1per), one commit on master `d3f00198f6`. **#32995 needs it merged
first**: RP2350 sends DShot from the PIO and has no DMA handle. The same
checks are in #140 `9931a4f604` there, with one more that is redundant and was
left out here. AP-Review: ACCEPT; its host test with no handle fails on master
and passes with this. CI green. No human review yet.

It changes nothing for STM32: `setup_group_DMA()` makes the handle for every
group that sends DShot. Flash +8 bytes on MatekH743, MatekF405, TBS_LUCID_H7,
MatekL431-Periph and iomcu-dshot.

## Measured

TBS_LUCID_H7, disarmed, bidirectional DShot600 on motors 1-4, 41 s each, with
counters in both builds to show that the changed lines run:

| | Master | This PR |
|---|---|---|
| DShot sends per second | 6923 | 6922 |
| Sends given up for lack of time | 7755 | 7706 |
| DShot commands sent | 2459 | 2454 |
| Contended DMA locks, motor channels | 0 | 0 |

No internal errors. No ESC replied on that board, so this covers sending only.
It was run after the PR opened, and the description was updated with it.

Seen in passing, not looked into: master gives up about 190 sends a second
here, 2.7%, with the locks uncontended.

## Reproduce

Run `tools/instr_dma.py` in a checkout of `d3f00198f6`, and in one of
`3d4a2fb3cd`. Build and flash each, then run `tools/dma.py`, which needs
`../35852/tools/lu.py` beside it.
