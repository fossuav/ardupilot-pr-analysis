# 35552 - AP_Param: keep the parameter count when a script adds a parameter

PR: https://github.com/ArduPilot/ardupilot/pull/35552 (branch `param-add-keep-count`)

**Merged 2026-12-15 00:03 UTC** at head `21b8acf599` (merge `cf94f647aa`); #35513
was rebased onto master the same day and no longer carries it.

Split out of #35513, which keeps the same three commits until this merges.
Each `add_param()` invalidated the parameter count and `param_io_timer`
recounted every parameter on the IO thread, above scripting's priority:
364 ms a recount on an RP2350, found by PCSR sampling (two thirds of core 0
in `next_group`, `group_id`, `check_frame_type`). Builds differing only by
these commits: RP2350 10 back-to-back adds 375 -> 48 ms each; TBS Lucid H7
a 594 KB applet's load 3.0 -> 0.53 s. Measurements and runs:
`../35513/README.md` (back to back, build heap) and `../35513/results/b2b/`.
`ScriptParamCount` fails with a build that counts each add twice; it cannot
see the speed (a SITL recount takes about a millisecond). `pr_body.md` is
the description as opened.

**2026-12-08 and 2026-12-11, flown:** the RP2350 Copter quad's alpha2 and
alpha3 builds carry these commits with #35513 (alpha3 `8889c3aec0`,
`beb6091b9c`, test `856b8e883f`). AutoAcro's applet adds a table of 52
parameters at its first run, which took 3.40 s on 2026-12-08 (log 25,
`STAT_BOOTCNT` 86; `../32995/bench-2026-12-08.md` section 5) and
3.3-4.2 s at the four boots of 2026-12-11 (logs 29-32, `STAT_BOOTCNT`
98, 99, 102, 103), against 19.86 s for 52 on the RP2350 bench without
them. The flights' first run is the whole applet's top level, from an
image of 18 files, so it is not the bench's 52-add figure; only the
order of magnitude compares.
