# STM32H5 support (H563/H573)

**Draft: [#35810](https://github.com/ArduPilot/ardupilot/pull/35810)**, opened
2026-12-23 from `andyp1per/pr-h5-v2`, head `f68349e0a2`, 80 commits, 59 files.
Parked as a work in progress. It has had no `/pr-review` and no human review.

It adds the H5 to AP_HAL_ChibiOS, with a bare Nucleo-H563ZI (`NucleoH573`,
board ID 1178) as the first board, and Renode models with a made-up flight
controller, `TBS_LUCID_H5`, to run the sensor drivers.

**Nothing here has flown.** The evidence is a bench Nucleo with no sensors
attached, and an emulator. The emulator shows that our driver logic works
against models written from the reference manual, not that the silicon behaves
that way. Where both cover a thing, believe the Nucleo.

## Dependencies

| PR | What | State 2026-12-23 |
|---|---|---|
| [ArduPilot/ChibiOS#119](https://github.com/ArduPilot/ChibiOS/pull/119) | the seven ChibiOS fixes, `pr-h5-fixes` at `aeb958d2e3` | open, no review. **Blocks #35810**. Rebuilt 2026-12-23 from the commits merged upstream; `1e95cd24f0` before that |
| [chibios#904](https://github.com/chibios-upstream/chibios/pull/904) | C5, H5, U3 and U5 timer register layout | **merged 2026-12-23** as `1bbfb1cb79`; the review asked for the C5, which has the same layout |
| [chibios#905](https://github.com/chibios-upstream/chibios/pull/905) | H5 I2C4 and TIM12-14 vectors | **merged 2026-12-23** as `0932364c24`, unchanged |

The branch pins ChibiOS `269218483c`, which is only in a local clone: CI's
checkout stops with "not our ref 269218483c", so its red checks say nothing
about the code yet. The same fixes are in #119 on a newer base.

ChibiOS upstream already has the USB fix (#436), the TIM1 interrupt name
(#664) and the SDMMC interrupts. Look there before sending more H5 fixes.

## Before it leaves draft

1. When ChibiOS#119 merges, point the submodule at it and rebase.
2. Squash the early commits. Some later ones only repair earlier ones in this
   branch, and must not reach master as separate commits:
   - `AP_HAL_ChibiOS: read the RX DMA count when collecting received bytes`
     (the H5 DMA abstraction made every MCU read the TX count)
   - `AP_HAL_ChibiOS: restore FLASH_CR_STRT for F1, F3, F4 and F7 erases`
   - `AP_HAL_ChibiOS: restore the newline at the end of flash.c`
   - the clock tree, ADC define and system timer updates
3. Build every commit. This has not been done.
4. Move Renode and `TBS_LUCID_H5` to a PR of their own.
5. Run `/pr-review`.

The convention check passes except for the two commits that pin ChibiOS.

## What has been shown

Nucleo = tier "bench": real silicon, no vehicle, sensors simulated on the
board. Renode is tier 2. The files at `896b980076` and `f68349e0a2` are
identical (only a commit subject changed).

### Nucleo-H563ZI, 2026-12-22

At the final DMA allocator and idle stack, on ChibiOS `269218483c`:

| Check | Result |
|---|---|
| Internal errors, idle stack | 0; 104 bytes never used (40 before the fix) |
| DShot300, TIM1 CH1-4 | all four pins right, 301 kbit/s, values 248/648/848/448 as sent |
| Bidirectional DShot | 27642 RPM decoded on all four, from a **synthetic reply** driven onto the pins with the pull-ups (`tools/esc.sh`), not an ESC |
| SPI1 on the pins | 256 bits as sent, 1.95 MHz |
| I2C1 on the pins | address, NACK and stop right, SCL 10.26 us; no device, internal pull-ups only |
| ADC | follows PA0 when it is pulled |
| Firmware upload over USB | 14 s |

Earlier the same day, before the DMA allocator changed and not repeated:

| Check | Result |
|---|---|
| USB MAVLink | 1193 parameters in 9.5 s, no loss |
| USART3 DMA (ST-Link port) | all parameters, 80 of 80 commands answered |
| CAN | internal loopback only |
| Watchdog | resets, and the reason is reported |

### Renode, `TBS_LUCID_H5`, 2026-12-22

| Check | Result |
|---|---|
| Boot | "ArduPilot Ready", two ICM-42688s, DPS310, OSD, battery ADC, EKF3; no internal errors over 83 s |
| microSD log of a flight | 48,907 messages over 92 s, none corrupt, `DSF.Dp` 0 |
| Copter mission | passed three times: 10.2 m and 10.3 m high, then 10.5 m on ChibiOS `1e95cd24f0` |
| Parameters | 1231 fetched over MAVFTP; kept over a reboot in emulated flash |
| DroneCAN | node 10 answers GetNodeInfo |
| `Tools/renode/tests` | 243 passed, 39 skipped |

The mission is the one in `test_physics_flight.py`: it arms by force, with
arming checks off and **PWM outputs**. It says nothing about pre-arm checks
or DShot.

### Other boards

- `hwdef.h` as generated for the 484 other boards is unchanged by the DMA
  allocator commit. The two H5 boards do differ, so the comparison can fail.
- MatekF405, KakuteF7, CubeOrange and the MatekL431 bootloader build. None
  has been run with the shared UART, flash and CAN changes.

## Not shown

- No real SPI or I2C sensor, CAN bus, ESC, motor or RC receiver.
- microSD, TIM12 as the system timer: Renode only. I2C4, TIM13 and TIM14: not
  run at all.
- Parameter storage when a flash sector fills and it switches sector.
- The H5 bootloader in Renode; ESC passthrough anywhere.
- CPU load with real sensors. The Nucleo showed about 23% on simulated ones.
- Ethernet is not set up. Only the H563/H573 has an MCU definition.

### Open fault: serial loss with two links

With the ST-Link UART and USB both carrying MAVLink, 9.3% of messages were
lost in an 18 s run. One run, no cause known. Repeat it for longer before
theorising: the bridge, WSL and the ST-Link are all in the path, and the UART
alone was clean for 48 s.

### The emulated mission fails now and then

Its landing check allows 1 m of altitude, and the reading after landing varies
by more than that allows for (2026-12-23, same ArduPilot code, two ChibiOS
heads):

| ChibiOS | Flights | Landed altitude | Over 1 m |
|---|---|---|---|
| `1e95cd24f0` | 11 | mean -0.05 m, sd 0.62 | 0 (worst 0.98) |
| `aeb958d2e3` | 10 | mean -0.26 m, sd 0.64 | 2 (-1.05, -1.35) |

The two binaries differ only in the order of the calls in `irqInit()`, where
two handlers are placed, and the version hashes. The simulated barometer
returned to its starting value within 0.03 m in every flight, so the error is
in the estimate, not the landing. Not looked into further. Six flights at once
is fine on a 24-thread machine; twelve all timed out in the air.

## What the H5 does differently

Each of these cost time to find.

| Behaviour | Consequence |
|---|---|
| The USB transfer interrupt comes before the last packet memory writes (erratum ES0565 2.20.1) | wait 800 ns before reading a packet, or uploads corrupt |
| The ICACHE covers the read-only flash area, and a cached read of it is a bus fault | an MPU region makes it non-cacheable |
| The UID also faults on a byte read | `memcpy()` from it crashes; use the copy made at startup |
| Reading OTP that was never programmed is an ECC error and an NMI | the uploader reads OTP first, which hung the bootloader |
| The ICACHE holds data reads of flash | the check after a write saw the old contents; invalidate it |
| SER stays set after an erase | the next write fails with a sequence error |
| Flash is written 16 bytes at a time | `AP_FlashStorage` treats it as an H7 |
| Stopping a GPDMA channel raises no completion interrupt | the UART idle interrupt collects the data itself |
| GPDMA memory-to-peripheral needs DREQ set | UART transmit did nothing without it |
| The timers must be told which event triggers a DMA burst | DShot needs it |
| CCR5, CCR6, CCMR3, DCR and DMAR are at the G4's offsets | burst DMA wrote the wrong registers |
| Backup registers read as zero until the RTC bus clock is on | fast boot and the watchdog's saved data were lost |
| PA0 and PA1 are ADC channels 0 and 1, not the H743's 16 and 17 | both read a constant. Channel 0 also needs OP0 set |
| ChibiOS's ARMv8-M port gives the idle thread 16 spare bytes, not 64 | `stack_overflow` internal error about a minute after boot |

### GPDMA allocation

There are 16 channels and any request can use any of them, so `Shared_DMA`'s
"stream" is just a channel number. `dma_resolver.py` gives a channel first to
what cannot share (UART RX, ADC, `DMA_NOSHARE`), then to the rest in priority
order, then shares by the same rules as other MCUs.

Bidirectional DShot's input capture uses the channel of the timer's update
request, as the two are never active together. I2C's channel is
`STM32_I2C_I2Cn_GPDMA_CHANNEL`: ChibiOS already uses `..._DMA_CHANNEL` for a
mask.

## Tried, and wrong

| What looked right | Why it is not |
|---|---|
| One GPDMA channel per peripheral: there are 16, so sharing is not needed | a fully equipped board runs out before the timers and silently gets PWM instead of DShot. The bare Nucleo never showed it |
| "The Nucleo passes": it boots, talks and flies its simulation | it had been raising the stack internal error all along; the error count was not being read. Read `errors_count1` and `errors_count2` of `SYS_STATUS`, which carry the internal error mask, in every run |
| The emulated copter flew on DShot | the firmware had fallen back to PWM. Check the `RCOut:` line, not `MOT_PWM_TYPE` |
| With real DShot the emulated copter does not lift off, so H5 DShot is broken | Renode's physics bridge passes DShot values as 0 on every MCU |
| The H5 clock is 1.9% out | it was the WSL clock; the board agreed with Windows to 40 ppm. Do not time a board against WSL |
| A rebuilt ChibiOS shows the fix did not work | waf does not relink the firmware when only `libch.a` changes. Delete `build/<board>/bin/arducopter` and `build/<board>/unpatched/arducopter` first |

The timer fix in ChibiOS#119 also applies to the U3 and U5. Every CMSIS
header for them in the tree has the same offsets, and upstream's review of
chibios#904 built both, but neither has been run. Upstream's version also has
the C5, which ArduPilot's ChibiOS has no port for.

## Reproduce

Until ChibiOS#119 merges, check out `pr-h5-fixes` from `andyp1per/chibios` in
`modules/ChibiOS`.

Emulator:

    ./waf configure --board TBS_LUCID_H5
    ./waf copter
    Tools/renode/run.py TBS_LUCID_H5

Mission: apply `tools/fly_h5.diff` to a copy of `test_physics_flight.py`,
configure with `--default-parameters 35810/tools/h5copter.parm`, build copter
and the `renode-physics` SITL tool, and run its `copter` scenario.
`FRAME_TYPE 12` matters: without it the copter crashes at takeoff.

Nucleo: configure `NucleoH573`; the application starts at 32 KB, after the
bootloader. USART3 is the ST-Link's virtual COM port at 57600.

## Files

The bench scripts run OpenOCD for Windows from WSL; `oocd.sh` and `gdb.sh`
have its path. The board needs no logic analyser: it samples its own pins.

| File | Use |
|---|---|
| `tools/oocd.sh`, `gdb.sh`, `h5.cfg` | OpenOCD commands, and GDB, over the ST-Link |
| `tools/la.sh` | sample a GPIO port with spare GPDMA2 channel 7, paced by TIM3 |
| `tools/dec.py` | decode those samples as PWM or DShot |
| `tools/esc.sh`, `esc.py` | drive a synthetic ESC reply onto the TIM1 pins |
| `tools/stacks.gdb` | free stack of every thread |
| `tools/vec.py` | compare ChibiOS vectors and numbers with the CMSIS header |
| `tools/fly_h5.diff`, `h5copter.parm` | the emulated mission |
