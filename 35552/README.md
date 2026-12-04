# 35552 - AP_Param: keep the parameter count when a script adds a parameter

PR: https://github.com/ArduPilot/ardupilot/pull/35552 (branch `param-add-keep-count`)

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
