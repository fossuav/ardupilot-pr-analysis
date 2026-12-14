# PR #33366 - true CPU load from the idle hook, and Copter's takeoff check on it

robertlong13's PR, not ours. The SFD beta carries it.

## Status (one line)

Open upstream since 2026-06-08 with Andy's CHANGES_REQUESTED of 2026-07-29
("I will need to test on my hardware"); the code comments were answered,
and no hardware test of the change is recorded. Never AI-reviewed. Head
`a6d8b8cc06` since the 2026-12-14 rebase onto master.

## What it does

From the PR: the ChibiOS idle hook measures the true CPU load (from #30913)
and logs it in a PM2 message. BRD_IDLE_STATS becomes a bitmask of readers,
each with its own window. It fixes threads.txt halting the measurement, and
an init that read a parameter before parameters were loaded (found on a
hardware debugger on a CubeOrangePlus). Copter's takeoff check uses the
windowed load against TKOFF_CPU_AVG (95%) and TKOFF_CPU_PEAK (99.5%), and
fails closed when enabled without a valid window.

SFD carries it for a beta flight whose takeoff the CPU load check blocked.
Open from Andy's field-data comment of 2026-10-30: whether the 99.5% peak
default has margin at an 87% average with the fast rate thread.

## Parameter indices

TKOFF_CPU_AVG/PEAK take ParametersG2::var_info2 60/61 on the PR, and #32475
takes 60/61 for THROW_SRC_SET/THROW_DROP_CNF against master, so whichever
merges second renumbers. The SFD beta has them at 41/42
(`Tools/SFD/REFRESH_NOTES.md` in the beta, "Parameter indices").

## 2026-12-14: rebased onto master (maintainer edit)

Master's #34070 (merged 2026-11-02) runs `takeoff_check()` on boards
without ESC telemetry, narrowing its `#if HAL_WITH_ESC_TELEM &&
FRAME_CONFIG != HELI_FRAME` to `FRAME_CONFIG != HELI_FRAME`. That
conflicted with "Copter: use windowed CPU load for takeoff check": master's
guard is kept with this PR's body under it. The commit's parameters and
state were inside the ESC telemetry block, so TKOFF_CPU_AVG/PEAK and
`takeoff_load_*` moved to `FRAME_CONFIG != HELI_FRAME &&
AP_CPU_IDLE_STATS_ENABLED`; indices unchanged. With the old guards a
CubeOrange built with HAL_WITH_ESC_TELEM 0 fails on `takeoff_cpu_avg_max`
(tier 2: compiled).

7 commits; the tree equals master merged with the old head apart from those
guards. Builds: SITL copter and heli, CubeOrange, and CubeOrange with
HAL_WITH_ESC_TELEM 0 and AP_EXTENDED_ESC_TELEM_ENABLED 0, whose binary has
both parameters and the CPU check. TakeoffCheck passes; SITL has no idle
stats, so the CPU path itself is not run there. Pushed to robertlong13's
branch, `5c87069c35` -> `a6d8b8cc06` (force). No comment posted on the PR.
Record of the pass: `Tools/SFD/PR_STATUS.md` in the SFD beta, "2026-12-14".

Open, as on the old base (range-diff shows these commits unchanged):
commits 4-6 do not build on CubeOrange on their own. "AP_HAL: add PM2
message and windowed load reader" removes `get_system_load()` from
`AP_HAL::Util` while ChibiOS still overrides it and Copter still calls it,
until "multi-reader windowed CPU load" and the takeoff check commit.

## Reproduce

    ./waf configure --board CubeOrange && ./waf copter
    ./waf configure --board CubeOrange --extra-hwdef noesc.dat && ./waf copter
    ./waf configure --board sitl && ./waf copter heli
    Tools/autotest/autotest.py test.Copter.TakeoffCheck

where `noesc.dat` holds `define HAL_WITH_ESC_TELEM 0` and `define
AP_EXTENDED_ESC_TELEM_ENABLED 0`.
