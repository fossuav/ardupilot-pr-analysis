# 35554 - AP_HAL_ChibiOS: clear the bank select for a bank one erase on STM32L4+

PR: https://github.com/ArduPilot/ardupilot/pull/35554 (branch `l4plus-bank-select`)

**Merged 2026-12-15 00:14 UTC** at head `f0c532307b` (merge `d6813a3081`); #35513
was rebased onto master the same day and no longer carries it.

Split out of #35513, which keeps the commit until this merges. PixFlamingo
(STM32L4R5, 2 MB, 4 KB pages, bank two from page 256) keeps storage in
pages 5-6 and a Copter build is 1.47 MB, so a stale BKER would erase 4 KB
of firmware at 1 MB + 20 KB. Latent on master: the only run-time erasers
(Storage, the ROMFS bootloader update, the secure-command bootloader write)
all erase bank one, the crash dump writes without erasing, and a reset
clears FLASH_CR. PixFlamingo Copter and bootloader build (the bootloader
needs a fresh output folder after another board's build in the same tree);
no L4+ hardware. `pr_body.md` is the description as opened.
