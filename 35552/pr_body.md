### Summary

If a Lua script adds its own parameters, the autopilot recounts every parameter after each one it adds, and the script waits while it does. On an RP2350 a recount takes 364 ms, so each `param:add_param` cost 375 ms; on an H743 a 594 KB applet adding 52 parameters took 3.0 s to load. `add_param()` now keeps the cached count current instead of invalidating it: 48 ms an add on the RP2350, 0.53 s for the H743's load.

### Classification & Testing (check all that apply and add your own)

- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested on hardware

Each pair of builds differs only by these commits:

| | master | this PR |
|---|---|---|
| RPI_UAVFC (RP2350, #32995), 10 `param:add_param` calls back to back, each | 375 ms | 48 ms |
| TBS Lucid H7, Copter, a 594 KB applet adding 52 parameters as it loads | 3.0 s | 0.53 s |

The 48 ms is the one recount `add_table()` still causes, spread over the ten, plus about 10 ms an add. PC sampling on the RP2350 during a loop of adds put two thirds of core 0 in the parameter walk (`AP_Param::next_group`, `group_id`, `check_frame_type`), on the IO thread's `count_parameters()` in `param_io_timer`, which runs at a higher priority than scripting on the same core.

The new `ScriptParamCount` autotest adds parameters from `update()`, after `add_table()` has been counted: with gaps, one added twice, a restart that hides them and adds them again, and a restart with fewer. After each, a full download must agree with the count. A build that added two per parameter fails it (1456 counted, 1453 downloaded); a temporary print showed each first add taking the new branch and the repeat not. It guards the count, not the speed: a recount takes about a millisecond in SITL, so going back to invalidating still passes it. `ScriptParamRegistration` and `ParametersDownload` pass.

### Description

`add_param()` invalidated the count, and `param_io_timer` recounts an invalidated count by walking every parameter. A hidden parameter becoming visible adds exactly one, and one already visible (a script running again) adds none, so `add_param()` now adjusts a current count under `_count_sem`, which a recount holds for its whole walk; a stale count is left for the recount already due. Every reader goes through `count_parameters()` under that semaphore (`GCS_Param`, `AP_Filesystem_Param`), so each sees the number a recount would give.

`add_table()` still invalidates: on a reload it hides the parameters the table had, so a script pays one recount per load rather than one per parameter.
