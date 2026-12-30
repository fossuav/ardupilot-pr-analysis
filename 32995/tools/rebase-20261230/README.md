# #32995 rebased, 2026-12-30

108 commits at `a137f5a41d`, on master `c48f309951`, to 107 at `1a31de5fa8`,
on `e7777fe4a9`, pushed to `davidbuzz` with Andy's grant. The old head is the
local branch `pre-rebase/rp2350-v5-20261230`.

- Old #107 `29d695efec` went: #35853 is master's `e7777fe4a9`.
- Old #108 `a137f5a41d`, which sets the define to 0 for RP2350, is now #13
  `e86ac78723`, just before the commit that adds RP2350 motor output. Later
  than that, the commits between would lock a null DMA handle, and #104 would
  still cancel frames (derived from the source, not run).
- One conflict, in #104 `e51ecc278f` "send the newest motor values", on the
  `#if` #35853 had changed: master's line kept, with our comment.
- `git range-diff` shows only those three changed or moved; every message kept. The
  tree is a merge of the old head with master, conflict resolved.

So old #13-106 are now #14-107. `new.lst` lists the commits and `results.tsv`
the builds (commit 0 is master; STM32 with consistent builds): 35 builds, none
with a warning, every STM32 binary identical to master's. Not every commit
was built, and MatekL431-Periph was not. `rp2350_ramfunc2_update.py` finds
the registries match RPI_UAVFC Copter.
