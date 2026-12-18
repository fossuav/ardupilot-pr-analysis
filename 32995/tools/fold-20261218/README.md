# #32995 fold of 2026-12-18

Rebuilds #32995 from `434ef2238d` (102 commits, `old.lst`) as local branch
`fold/32995-20261218b`, head `1c1201a44e` (99 commits, `new.lst`), with the same
tree; pushed to `davidbuzz` on 2026-12-18. The first run, `fold/32995-20261218`
at `6cb59e9979`, was pushed before it and replaced: it took each message from
`git log --format=%B`, which adds a newline that `commit-tree` keeps, so 98 of
its 99 messages ended in a blank line. The script now takes the raw message and
checks every one against its original; the trees of the two runs are identical
commit for commit, so the builds below stand for both. Logs 34 and 35 of 2026-12-18 flew what it folds:

- the two ChibiOS pin bumps (`ff236f30ee`, RTC alarm fixes; `434ef2238d`, ADC
  and PAL SMP fixes) into #1 `603af13bf1`, so every commit pins #113
  `6809535eb3`; #1's message takes a paragraph naming the drivers
  (`msg1.orig` against `msg1.new`);
- #49 `d52465cae1`, the PIO UART half-duplex echo window, into #45
  `6dd8dd640c`, which had the echo check in the form #49 rewrites (#9 has it
  too, but #49's program change has no source to land in before #35); #45's
  message takes #49's three paragraphs (`msg45.orig` against `msg45.new`).
  Log 34 ran SmartAudio half duplex on SERIAL4 (PIOUART1) through its flight.

`fold32995.py REPO OLD_HEAD BASE BRANCH` writes the commits with `commit-tree`
from a scratch index, keeping authors, committers and dates, and checks the
head tree against the old head's and each commit's tree against its
original: only the pin, plus exactly #49's patch at #45-#48.

`sweep.sh` ran the builds in a worktree (`results/`, positions from 1 in
`new.lst`). Its first run stopped because the worktree's ChibiOS came from
ArduPilot/ChibiOS, which does not have the pin; it now fetches it from the main
checkout's ChibiOS first.
