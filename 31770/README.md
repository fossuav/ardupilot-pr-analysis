# PR #31770 - DFU mode via the STM32 system bootloader

## Status (one line)

Open upstream since 2025-12-22, parked: tpwrules asked for changes on
2026-04-02, and AP-Review's REQUEST CHANGES of 2026-09-12 (at `acd7776259`)
is stale against the head. Head `2fe8f48cef` since the 2026-12-08 rebase
onto master. No measured analysis is recorded here; this entry exists so
the archive covers every PR the SFD beta carries.

## What it does

From the PR: MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN with param1-4 = 42, 24, 71,
99 reboots into the STM32 ROM system bootloader for USB DFU upload. The
firmware sets `boot_to_dfu` in the persistent data and reboots with
RTC_BOOT_HOLD; the bootloader, in `main()` after `init_uarts()`, tears down
the USB OTG FS peripheral, cleans and disables the caches on Cortex-M7 and
restores the CPU's power-on state before jumping to the ROM (H7, F7 and F4
addresses). It replaces the `__entry_hook` approach, which stopped working
after a ChibiOS upgrade: dirty D-cache lines survive the reset and the
ROM's USB core reset then hangs, and a cache clean before CRT0 init is a
no-op. Derived from the PR description, not measured here.

## 2026-12-08: rebased onto master

tridge's libstdc++ terminate stub (`0fd0119ade`, 2026-12-05) sits above the
`__entry_hook` block this PR removes, in
`libraries/AP_HAL_ChibiOS/system.cpp`: master's stub kept, the hook
dropped. Onto master `9eebb3a8b2`, 11 commits; the tree equals master
merged with the old head outside that file, range-diff shows only context
and a blank line. CubeOrange firmware and bootloader build (tier 2:
compiled). Pushed `ce7c7303c5` -> `2fe8f48cef` (force). Record of the
sweep: `Tools/SFD/PR_STATUS.md` in the SFD beta, "2026-12-08 (evening)".
