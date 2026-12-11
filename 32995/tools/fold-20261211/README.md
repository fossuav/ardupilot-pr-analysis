# #32995 fold of 2026-12-11

Rebuilds #32995 from `220b33ead4` (117 commits, `old.lst`) as `9425ed47f6`
(100 commits, `new.lst`) with the same tree, folding the commits that logs
29-32 of 2026-12-11 ran, the docs commits and the Plane fold due since
2026-12-05 into the commits they amend.

- `fold32995.py report` applies each folded commit's hunks, in their original
  order, to every earlier version of the file from where its text first
  appears (or from a set position for code), and prints what did not apply.
  `custom.json` holds the hand-written replacements for text the hunks cannot
  reach: old setting names in the board hwdefs before the shared settings
  moved to `rp2350_mcuconf.h`, and the old boot sequence in comments and
  `DEVELOPMENT.md`. `fold32995.py build BRANCH` writes the commits with
  `commit-tree`, keeping authors and dates, with the messages in
  `messages.json` (made by `messages.py`).
- `residue.py` scans every new commit for the old names and wording;
  `dump.py` prints a transformed file at one position.
- `sweep_rp.sh` and `sweep_st.sh` ran the builds; `results/` has their output.
  Positions in the result files count from 1 in `new.lst`.
