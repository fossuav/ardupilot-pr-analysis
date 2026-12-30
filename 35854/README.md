# PR #35854 - check acquire_bus() in SPI clock_pulse()

Analysis archive for [ArduPilot/ardupilot#35854](https://github.com/ArduPilot/ardupilot/pull/35854).

**2026-12-29:** merged as `14a4e205d0`, and gone from #32995. Still not run on
an STM32 board with an SPI SD card, as far as these notes record.

**2026-12-25:** opened at `c820175229` (branch `pr-spi-clock-pulse-acquire`
on andyp1per), one commit on master `d3f00198f6`. The same change is #142
`c883afb459` in #32995. AP-Review: ACCEPT, by reading, a host test and a
MatekF405 build. CI green. No human review yet.

`clock_pulse()`, used to start an SD card on SPI, ignored a failed
`acquire_bus()` and started the transfer anyway. On STM32 it cannot fail
there, since the semaphore has just been taken (derived from the source, not
measured). On RP2350 it also fails when the bus got no DMA channels. Flash +32
bytes, none on iomcu-dshot.

**Not run on STM32 hardware, and the failure not provoked.** The Lucid H7 has
its card on SDMMC. It needs one of the 52 master boards with an SPI SD card;
the test is that the card still mounts and logs.
