# MSP VTX table: OpenPixelOSD, OpenVTx and ExpressLRS against ArduPilot (AP_MSP)

Not opened yet. Branch `pr-msp-vtx-table` (12 commits on master
`a74db4b1e6`), worktree `ardupilot-msp-vtx-table`. Rename this directory
to the PR number when it is opened.

## Status (one line)

2026-12-14: written, every commit builds, unit tests and four MSP VTX
autotests pass (also with #35191 underneath); the two new autotests and
the two changed ones fail on master. +1776 bytes on an H743. Not on
hardware. Not reviewed (/pr-review not run). Draft description in
`PR_BODY.md`.

## The report

An SPRacingH7NFAIO with an OpenPixelOSD VTX (MSP DisplayPort, MSP VTX
control) never left its 5880 MHz boot frequency, and VTX_BAND/CHANNEL/
FREQ/POWER were reset to R8 5917 MHz 25 mW at every boot. The report came
with a capture of the VTX's transmit side at power-up and an LLM's
analysis of it. The capture and the OpenPixelOSD source were supplied
privately and are not committed here.

The capture (tier 1 for what the VTX sends): the VTX polls MSP_VTX_CONFIG
every 400 ms; 10.7 s in, one burst of 14 frames: a clearing
MSP_SET_VTX_CONFIG `00 00 01 00 00 00 00 05 08 00 00 05 08 07 01`, seven
MSP_SET_VTXTABLE_POWERLEVEL with values 1, 25, 50, 100, 150, 200, 250 and
labels the same in mW, five MSP_SET_VTXTABLE_BAND (MSPv2), MSP_EEPROM_WRITE;
then it polls every 400 ms to the end (134 polls in 60 s).

## The LLM's claims, checked against the code (tier 3)

| Claim | Verdict |
|---|---|
| VTX ignores every config AP sends | True. AP reported `table=0`, OpenPixelOSD's `handle_msp_set_vtx_config()` returns on it. Matches the capture (polls never stop) |
| VTX's clear frame puts its counts in the band/channel fields | True: bytes 7-8 are band/channel in betaflight's layout; 5/8 reads as R8 |
| VTX sends power in mW | True. HDZero sends dBm (14/23/27/30), ExpressLRS `{1, RACE_MODE, 14, 20, 26}` |
| AP's ack of EEPROM_WRITE makes the VTX save | True, but the VTX's bug alone: betaflight acks every command; OpenPixelOSD parses `<`/`>` and never passes it on |
| `configRequest` never decremented | True |
| A: AP saves the clear frame as the user's settings | True |
| B: power levels learned in the wrong unit | True and worse than stated: every non-standard value lands in the one custom slot, which stays Active, so `msp_vtx_get_power_index()` saw one level and returned 1 (1 mW on this VTX) for every VTX_POWER. The LLM's 25/100/400/800 -> 1-4 table is wrong |
| B: index order would not match even in dBm | True; ExpressLRS's sentinels move every level two places |
| C: VTX_FREQ changed alone has no effect | True |
| D: AP never records what it sent, so a change back to a boot value is never sent | **Only on the base backend's scheduler gate** (`have_params_changed()`, the DJI backend). DisplayPort, which this board uses, gates on `vtx.get_enabled()` and compares with `_vtx_pushed`, so a change back is sent. My first account to Andy said True; corrected the same day. What is true on DisplayPort: `_current_*` never updated, so the OSD's VTX power showed the boot value |
| E: other VTXs push their table every boot too | True for ExpressLRS/OpenVTx from their source: their clear frame carries fixed F4/power 3; not run against AP |

## What the other VTX firmwares do (tier 3, read from source)

- HDZero (`hd-zero/hdzero-vtx` `src/msp_displayport.c`): never reads the
  FC's table flag or counts; handshakes only with FC_VARIANT BTFL/QUIC
  (AP reports BTFL with the BTFL-symbols option); applies the FC's
  MSP_VTX_CONFIG first, then `InitVtxTable()` sends a SET_VTX_CONFIG with
  **clear = 0** and its real (now AP's) band/channel/power, bands, power
  levels in dBm with mW labels, EEPROM_WRITE. So AP adopting incoming
  frames was harmless for HDZero, which is what it was written against.
- OpenVTx (`src/src/mspVtx.c`, MSPv2 over a UART) and ExpressLRS
  (`src/lib/MSPVTX/devMSPVTX.cpp`, a port of it): poll MSP_VTX_CONFIG; if
  the counts are not 6/8/5, send a clear frame with F4 and power 3; then
  read back every power level (MSP_VTXTABLE_POWERLEVEL) and band
  (MSP_VTXTABLE_BAND), SETting any that differ; EEPROM_WRITE; only then
  follow pushed MSP_VTX_CONFIG. They keep the band/channel/power from the
  first answer whose counts match. AP answered neither read, so they never
  got past the counts.
- ExpressLRS's own receiver VTX reaches the FC by MSP over CRSF, which AP
  does not implement at all, and gives up 5 s after its own boot. So
  "compatible with ExpressLRS" here means its protocol, as OpenVTx speaks
  it over a UART; the CRSF transport is a separate, missing feature.
- Betaflight (`src/main/msp/msp.c`): always reports `table=1` with its
  stored counts (0 when empty); adopts every SET_VTX_CONFIG including a
  clearing one (once, at first pairing, since it then persists the table).

## The change

1. `AP_VideoTX::get_power_mw_for_dbm()`: dBm -> mW using the built-in
   levels' mW (26 dBm is 400, not 398; 27 dBm 500, not 501, which would
   otherwise select the 200 mW level for VTX_POWER 500).
2. `AP_MSP_VTXTable`: the declared counts, bands and power levels, handled
   as betaflight's msp.c (upper case, space padded, refused past the
   declared counts, read back for any of 8 bands/levels). Power in mW from
   the label when it is a number, else the value as dBm.
3. Report `table=1` with the declared counts; store SETs; answer the two
   reads; power index both ways from the VTX's own table, falling back to
   the old 25/100/400/800 plan before any table.
4. Remove the AP_VideoTX helpers only MSP used (and the never-called
   `update_power_mw()`).
5. Record what the VTX is on (`set_band` etc.), for the OSD; the base
   backend's gate now leaves the push decision to `vtx_should_push_config()`
   as DisplayPort already did.
6. Bound the 1.42 band/channel from the wire (read past `VIDEO_CHANNELS`
   before); band 0 + freq 0 no longer sets VTX_FREQ 0.
7. A clearing frame does not touch VTX_*. While the upload runs, answer
   with what the VTX reported (as betaflight would) and push nothing; at
   its EEPROM_WRITE, record its report as its state (power through the now
   complete table), let unset VTX_* follow it (`set_defaults()`), push the
   configured settings. Non-clearing frames (HDZero) are still adopted.
8. VTX_FREQ changed alone moves band/channel (`update_configured_channel_and_band()`),
   as SmartAudio/Tramp/CRSF do.
9. DisplayPort rx buffer 256 -> 512 when MSP VTX is built: the OSD thread
   reads every 100 ms and a table upload is one burst of 302 (HDZero, from
   its source) or 304 (OpenPixelOSD, from the capture) bytes. Tier 3; SITL
   cannot show a UART overrun.
10. An upload with no table message for 1 s is over (OpenVTx/ExpressLRS
    send one every 50 ms); every EEPROM_WRITE re-pushes.

Rejected or left out:
- Persisting the learned counts across boots: the VTX then re-uploads each
  boot, which is now harmless; storage would cost every board.
- Translating band/channel through the VTX's own band table: every VTX
  read uses betaflight's default order A,B,E,F,R(,L), the same as AP's first
  six; left as an assumption.
- Stacking on #35191 (j-w9, SmartAudio/Tramp fixes, Andy testing it): no
  dependency. With it merged, `set_defaults()` no longer saves the VTX's
  report into unset VTX_*, which suits change 7. #34520 (user bands) edits
  the same MSP functions and is ignored by Andy's decision; it will
  conflict.

## Evidence

Tier 2 (SITL, `a74db4b1e6` vs branch head `e9c8509de5`, 2026-12-14):

| Test | master | branch |
|---|---|---|
| `MSPVTXTableUpload` (the captured OpenPixelOSD frames, byte-identical) | fails: no push after the upload | passes: VTX_* unchanged, pushed R2 at level 4 (100 mW), 120 mW -> level 4, 250 -> 7, VTX_FREQ 5880 alone -> band 4 ch 8 and VTX_BAND 3/CHANNEL 7 |
| `MSPVTXTableReadBack` (OpenVTx/ExpressLRS state machine in Python) | fails: stays in GET_VTX_TABLE_SIZE | passes: GET_VTX_TABLE_SIZE -> CHECK_POWER_LEVELS -> CHECK_BANDS -> SEND_EEPROM_WRITE -> MONITORING, ends handshake on its own (5800, 3), VTX_* unchanged, then 5695 at level 4, 400 mW -> 5, 5880 |
| `MSPVTXConfig`, `MSPDisplayPortVTXConfig` (now declare counts first, as HDZero does, and check the reported table) | fail at the table check | pass |

With #35191 (`7fefcfb207`) underneath, the branch cherry-picks cleanly but
for one test-list conflict in `arducopter.py` (both add tests after
`MSPDisplayPortVTXConfig`); the combined tree `3aa3633589` passes the four
MSP tests and #35191's `SmartAudioVTX`, `SmartAudio21VTX` and `TrampVTX`.

Flash (`size_compare_branches.py`, copter): SPEDIXH743 (MSP VTX built)
+1776 bytes; MatekF405 (not built) unchanged. RAM: 256 more bytes of
DisplayPort rx buffer, and a 251 byte table allocated when a VTX first
declares one.

Unit: `test_msp_vtx_table` 7 tests (HDZero, ExpressLRS, mW and unlabelled
tables; read-back round trips). Every commit builds for SITL.

Test harness changes: the MSP client reads MSPv2 and error frames;
`wait_msp_vtx_config` polls every 0.1 s (it flooded the link to "Short
write" when a reply did not match).

## Open

- Hardware: SPRacingH7NFAIO + OpenPixelOSD (current firmware should now
  take AP's settings; its power levels are labelled in mW so they map).
  HDZero regression on hardware.
- OpenPixelOSD-side fixes to send to its developer: apply settings without
  a table; real band/channel/power in the clear frame; dBm values; act on
  requests only; count down `configRequest`; persist its config.
- MSP over CRSF for ExpressLRS receivers with a VTX: not in AP.
