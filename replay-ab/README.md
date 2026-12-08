# Replay A/B: did a commit act on a flight?

A fix may be folded into the commit it fixes only once a flight has run it
(the squash rule in each PR's record). Sometimes no message, event or log
field shows that the changed path ran. The evidence then comes from
Replay: replay the flight's log through the as-flown build with the commit
taken out, and compare the EKF cores Replay re-ran. A difference means the
commit acted on that flight. No difference means it did not, at least as
far as the EKF shows.

These scripts did that for SFD-O4 log114's squash audit (2026-12-05; see
`../33484/README.md` and `../35308/README.md`). The runs used the SFD beta
at `69aede6522`, the build that flew.

- `ab_revert.sh WORKTREE LOG OUTDIR COMMIT...` builds `tool/Replay` once
  for each commit given, with that commit taken out by
  `git revert --no-commit`. It replays LOG into `OUTDIR/run.<commit>/` and
  restores the worktree. A revert that conflicts is skipped.
- `ab_manual.sh WORKTREE LOG OUTDIR VARIANT...` does the same with a
  hand-made revert from `manual_variants.py`. Use it for a commit that no
  longer reverts cleanly at the tip.
- `manual_variants.py` holds log114's hand-made reverts, written against
  `69aede6522`. Treat it as a pattern to copy; it will not apply to another
  tree as it stands.
- `ab_compare.py BASE.BIN VARIANT.BIN [BASE.out VARIANT.out]` shows, for
  each re-run core (C >= 100), where XKF1, XKFA and XKF4 first differ and
  by how much. Given the two Replay stdouts, it also lists the EKF3
  messages only one of them printed.
- `lane_metric.py REPLAY.BIN T_FROM T_TO` compares the flow lane (core
  101) with the GPS lane (core 100) over a window: the horizontal velocity
  difference and the yaw difference. The core numbers are log114's lane
  layout.

The worktree must be clean, configured with `./waf configure --board
sitl`, and have every submodule. Initialise them with `git submodule
update --init --reference <main checkout>/<path> <path>`; the build stops
at the first missing one.

Replay the log through the unmodified build too (`Replay LOG` run in an
empty directory). Compare each variant with that output, not with the
flight's own cores.

Both scripts print an md5 for each Replay binary. A variant whose binary
matches the unmodified build's tests nothing. On log114 the reverts of
`c8a184b8c4` and `01f20e73d1` did this, because later commits had replaced
their code. `manual_variants.py`'s `spell` and `spell_and_dip` took their
place.

A hand-made revert can leave a variable unused, which fails the build
under `-Werror`; `(void)` it, as `zrate` does.

Replay re-runs only what the DAL logged. A commit acting on anything
outside it cannot be tested this way (see `../CLAUDE.md`).

## 2026-12-08: SFD-O4 log115 and the throw quad's log21

The same method for the squash audit of these two flights (see
`../33507/README.md`, `../33585/README.md`, `../32553/README.md`), on the
SFD beta at `02e1234be4`, whose code is `362ecfb687`, the build that
flew. Each commit was reverted alone at the tip, as `ab_revert.sh` does,
and both logs replayed. `ab_bytes.py BASE.BIN VARIANT.BIN BASE.out
VARIANT.out` compared the outputs: every re-run core record (C >= 100) of
XKF1-5, XKF7, XKFA, XKFS and XKQ byte for byte, with the largest
velocity, position and height differences where rows differ, and the
EKF3 messages. It reads a 26 MB Replay output in under a second, and
covers more message types than `ab_compare.py`.

The binary check above, done afterwards for the reverts that showed no
difference: all but two built a Replay binary of their own. The two that
did not were `01f20e73d1` (#34380's flow height limit under range finder
height, as on log114) and `a4752cc2ef` (a beta-only adaptation of
#33507's floor hold), so neither log can show them.
