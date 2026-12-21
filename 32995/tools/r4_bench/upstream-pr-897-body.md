## Summary

The RP2350 bootrom tries the EBh quad read first and falls back to BBh dual I/O when quad does not read correctly. A flash that ships with its Quad Enable bit clear therefore boots on BBh, and nothing in the port sets the bit, so XIP runs at half the data rate for the life of the board. The Puya PY25Q32HB ships that way: on an RPI_UAVFC board carrying one, `M0_RCMD` read `0x0000A0BB` (BBh, continuous read on).

`RP_QMI_SET_QUAD_ENABLE`, off by default, makes `rp_qmi_init()` look for that case before it applies the timing and continuous read options. If the bootrom's read format still sends its command and has no quad data, it reads status register 2 twice with 35h and, if the reads agree with bit 1 (QE) clear, writes the register back with QE set using 31h, then polls WIP before XIP returns. The direct mode clock is at most 25 MHz, as the rest of the register is written back as read. QE is non-volatile, so the write happens at most once, and from the next reset the bootrom's own scan finds EBh; nothing changes the read format at run time. A flash that does not answer reads as all ones, QE included, so it is not written. The change is the same in HAL and XHAL.

## Related

- Issue(s): none filed.
- Notes for reviewers:
  - The option is per board because the layout is per part: Winbond and Puya keep QE in status register 2 bit 1 and write that register with 31h. Macronix and ISSI parts take 35h as Enable QPI, after which the board cannot boot, and QE must not be set where IO2 and IO3 are not wired to the QSPI pins.
  - The direct mode helpers are local to `rp_clocks.c`. The EFL driver's are bound to its `EFlashDriver` and are only built with EFL.
  - The status poll after the write, and the drain after a timed-out byte, have no timeout, as in the EFL driver's ready wait and resynchronization: the flash rejects reads until the write ends, so XIP cannot come back sooner.

## Target Branch Check

- [x] This PR targets `master` — all changes land on `master` first (upstream-first policy);
      `stable-*` branches only receive maintainer-selected backports of commits already
      merged on `master`

## Scope

- [x] Change is focused and does not bundle unrelated work
- [x] I reviewed impact on other ports/configurations where relevant: RP2350 only, and nothing is compiled in unless the option is set.

## Mechanical Checks

- [x] Style check passed on changed `.c`/`.h` files
- [ ] Build check passed (POSIX simulator compile and relevant ARM target compile): the POSIX build was not run here (no 32-bit libc headers) and compiles no RP code. ARM, with GCC 10.2.1, `-Werror`, the option on and off: `RT-RP2350-PICO2` (the option alone), `RT-XHAL-RP-MULTI` (rp2350_pico2) and `testhal/RP/RP2350/XIP-VALIDATION-200MHZ`; with it off none of the new code is in the image. The RISC-V targets were not built.

## Testing

- [ ] Test run successfully locally
- Any other tests run on a device? In ArduPilot's fork (ArduPilot/ChibiOS#113, which carries this port), on an RPI_UAVFC with a PY25Q32HB, at 200 MHz with the flash at 100 MHz and continuous read on. A first version, which read the register once with the direct mode clock at 33 MHz, set QE: that boot still read BBh, and after the next reset `M0_RCMD` read `0x0000A0EB` and `M0_RFMT` `0x000482A8`, EBh with continuous read. ArduPilot's main loop load at default parameters fell from 35% to 23% on the same board. On EBh, four readbacks of the 1.5 MB image matched it, and 1,200 parameter saves through the EFL driver (program and erase, the format back on EBh continuous read after each) and 10 warm resets passed. This version, run on the same board with the quad test removed, read the register as `0x02` twice at 25 MHz, wrote nothing, and XIP came back on EBh continuous read, on two boots. Its write has not run on hardware, nor has a power-on reset after the write.

## Compatibility and Risk

- [x] No intentional public API/ABI break
- [x] Risks/limitations are documented below

A new option, off by default. The write is non-volatile and stays until something clears QE, which is why the option is per board and documented as only for parts with this status register layout.
