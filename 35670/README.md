# MSP VTX table: OpenPixelOSD, OpenVTx and ExpressLRS against ArduPilot (AP_MSP)

Not opened yet. Branch `pr-msp-vtx-table` (first version 12 commits, now 17: see the restructure below; on master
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

## 2026-12-14 (later): Andy's questions - were the removed AP_VideoTX functions needed, and should the table live in AP_VideoTX?

Removed functions (tier 3, plus a binary comparison):
- `update_power_mw()`, `get_num_power_levels()`, `get_power_mw_for_index()`,
  `get_power_index_for_mw()` all came in with Andy's own MSP VTX commits
  (`0ab5540f2b`, `165bbf9ca2`, 2026-06-06); `git log -S` shows no other
  commit ever touching them, and on master the only callers are in
  `AP_MSP_Telem_Backend.cpp` (`update_power_mw()` had none). No open VTX PR
  (#35191, #34520, #35405, #34379, #30895, #19497, #29950, #34896) adds a
  call; scripting has no VTX bindings.
- The branch's AP_VideoTX diff is two hunks: the new
  `get_power_mw_for_dbm()` (+16) and the removed block (-61). Nothing
  SmartAudio, Tramp or CRSF calls changed.
- `size_compare_branches.py` with `--consistent-builds`: MatekF405 copter
  (SmartAudio, Tramp, CRSF VTX built; MSP VTX not) is byte-identical to
  master. With #35191 underneath, its SmartAudioVTX, SmartAudio21VTX and
  TrampVTX pass (tier 2).

Found while checking (tier 3, not yet run): `msp_process_out_vtx_config()`
answers any MSP_VTX_CONFIG poll on any MSP port, and the branch made it
call `msp_vtx_update_configured_frequency()`, which writes VTX_BAND,
VTX_CHANNEL or VTX_FREQ. With a SmartAudio or Tramp VTX and something
polling MSP_VTX_CONFIG (HDZero in SmartAudio mode still polls it at
startup), a poll arriving between a VTX_BAND change and SmartAudio acting
on it takes VTX_FREQ as the newer setting and moves the band back. On
master that path wrote nothing. To gate on the MSP handshake
(`_vtx_config_received`), as pushes already are. Also minor: the DJI
backend's VTX_PARAMETERS slot is now ready whenever the VTX is enabled, so
without an MSP VTX it takes an empty scheduler slot each second; gate it
on the handshake too.

Where the table belongs: AP_VideoTX already owns what a VTX can do
(`_power_levels`, filled by SmartAudio 2.1's level list and by Tramp and
CRSF), the band plan (`VIDEO_CHANNELS`) and what the VTX is on
(`_current_*`). The MSP-declared levels and bands are the same kind of
state, held in AP_MSP only for want of a representation in AP_VideoTX: its
fixed built-in levels with one custom slot cannot hold a VTX's own ordered
list, which was bug B. Consequences of keeping it in AP_MSP:
- the RC power switch (`change_power()`, main thread) picks from the
  built-in levels and never sees the VTX's; with OpenPixelOSD (max 250 mW)
  and VTX_MAX_POWER 800 its top positions select 400-800 mW, which the
  index mapping clamps to 250 - three positions, one power;
- the 25/100/400/800 index plan is written twice, as
  `msp_vtx_default_power_mw` in AP_MSP and as a switch in
  `AP_CRSF_Telem.cpp` (same comment, same values).
Protocol state stays in AP_MSP: the handshake, upload/timeout, push burst,
the raw last frame for de-duplication. AP_VideoTX has no lock today
(written from the SmartAudio, MSP, OSD and RC threads and the main
thread); a table read by the power switch on the main thread while the OSD
thread uploads needs one (ARCH-9). Guard on `AP_MSP_VIDEOTX_ENABLED`
(AP_VideoTX_config.h already includes AP_MSP_config.h) and allocate on
first declaration so the F405 stays identical.

## 2026-12-14 (later): restructured with the table in AP_VideoTX

Andy's decision: the VTX's declared table lives in AP_VideoTX, and the RC
power switch and CRSF use it in this PR. Branch rebuilt as
`pr-msp-vtx-table-v4` (17 commits on `a74db4b1e6`, head `153e5257c0`);
the "The change" list above describes the first branch and is superseded
by this one. Same tree for the MSP behaviour, plus:

- `AP_VideoTX::get_default_power_mw()/get_default_power_index()`: the
  25/100/400/800 plan, one copy. CRSF's inbound VTX frame (index 0-3, else
  nothing) and the MSP fallback use it; no behaviour change. CRSF's own
  struct comment says index 0-3 is 25/200/500/800 mW while its code has
  always mapped 25/100/400/800; the code's mapping is kept, the comment is
  not ours to change here.
- `AP_VideoTX_DeviceTable` (`AP_VIDEOTX_DEVICE_TABLE_ENABLED`, which
  follows `AP_MSP_VIDEOTX_ENABLED`): counts, bands, power levels, the
  label/dBm power rule and level selection, with its own semaphore (written
  by the MSP or OSD thread, read by the power switch on the main thread);
  allocated by `AP_VideoTX::declare_device_table()` at the VTX's first
  declaration. AP_MSP keeps the wire format (parsing, betaflight's
  upper-case space-padded strings, replies) and the handshake state.
- `change_power()` split (no behaviour change), then the switch steps
  through the VTX's own distinct known levels up to VTX_MAX_POWER, the
  most powerful at position 5; the built-in path, including its
  position-5 override to VTX_MAX_POWER, is unchanged.
- The poll-path write found above is gated on `_vtx_config_received`;
  the DJI backend's VTX slot too.

Evidence (tier 2, SITL, head `153e5257c0`): the four MSP VTX tests pass.
Two new phases in `MSPVTXTableUpload`, each shown to fail without its
change:
- a VTX_FREQ set alone, then polled before any MSP VTX contact, must leave
  VTX_BAND/CHANNEL: passes; on the first branch's binary (ungated) the
  poll moved it to F8 (`deviceIsReady 0`, freq 5880) and the test failed;
- with VTX_MAX_POWER 100, switch positions 5 and 3 must give 100 and
  50 mW (OpenPixelOSD levels 4 and 3) and push them: passes; with the
  switch commit reverted position 3 gave 25 mW and the test failed.
Unit: `test_vtx_device_table` 8 tests (adds the switch's power list and the
default plan, every index CRSF can send). Every commit builds for SITL.

Later the same day: branch `pr-msp-vtx-table-v5` (head `9995d4b5`) adds a
phase checking the switch's built-in path before any table (position 3
400 mW, position 5 800 mW, as on master), since that function was split.
Four MSP tests pass. Flash (`size_compare_branches.py`, copter, against
`a74db4b1e6`): SPEDIXH743 +2296 bytes (was +1776 before the restructure);
MatekF405 +16 (CRSF's lookup and the split switch; MSP VTX not built).

With #35191 (`7fefcfb207`) underneath, the final branch applies with the
same one-line test-list conflict; the combined tree `9371b3fa` passes the
four MSP tests and #35191's SmartAudioVTX, SmartAudio21VTX and TrampVTX.
Branches: the final one is `pr-msp-vtx-table` (`9995d4b5`); the first
version is kept as `pr-msp-vtx-table-v1` (`e9c8509de5`) for the SHAs cited
above.

## 2026-12-14: full /pr-review of `9995d4b523` - REQUEST CHANGES

Six Claude reviewers (one per slice, one whole-diff) and six Codex cold
reads; every finding that drives an edit re-checked against the source.
Feature-off SITL builds (`AP_MSP_VIDEOTX_ENABLED 0`; and with
`AP_VIDEOTX_ENABLED 0`) build, the table and MSP table handlers absent.

### Corrected: the DisplayPort buffer commit was wrong

`dfd1a15543` ("hold a VTX table upload on a DisplayPort port") and the
claim above that a ~300 byte upload "usually" loses its end are wrong:
`AP_HAL_ChibiOS/UARTDriver.cpp` raises any rx request to
`HAL_UART_MIN_RX_SIZE` (512), doubled to 1024 on `HAL_MEM_CLASS_500`
boards, so `begin(0, 256, 768)` already had 512/1024. Also HDZero spaces
its upload frames with `WAIT(20)`, so it is not one burst. The commit
changes nothing; to be dropped. The reasoning was tier 3 and never
measured.

### Must-fix

1. OpenVTx (`src/src/mspVtx.c`) after an upload enters `SET_DEFAULTS`
   (l.444) and leaves it only on an `MSP_SET_VTX_CONFIG` frame (l.456),
   which no FC sends; it applies what it stored from our answer. We
   answered with its own clear-frame values (F4, idx 3), so it stays on
   F4 at every boot (our table is RAM). Fix: during an upload answer with
   the configured band/channel/freq and only the power index from the
   report.
2. The clear frame's placeholders became unset VTX_* and were pushed:
   OpenPixelOSD R8 5917 MHz (outside 5725-5875) and its 1 mW level for a
   fresh user; a user with VTX_BAND/CHANNEL set but VTX_FREQ unset had
   them overwritten by `set_defaults()` (FREQ filled from the report,
   then FREQ wins). Fix: as 1, the end of an upload records what we
   answered, not the clear frame's tuning.
3. A table declared with `clear=0` (HDZero sends counts in every SET) has
   no known level yet, so its power index was dropped and, for a fresh
   user, VTX_POWER 0 saved, then mapped to HDZero's 0 mW level: RF off.
   Master learned 25 mW through the default levels. And a non-zero
   request below the least powerful level picked the 0 mW level, which
   master's comment explicitly avoided for HDZero. Fix: default levels
   when no level is known (both directions); a non-zero request never
   selects a 0 mW level.
4. `dfd1a15543` (above).
5. `AP_VIDEOTX_DEVICE_TABLE_ENABLED` is overridable but 0 with MSP VTX on
   does not compile. Fix: derive it.

### Should-fix

- The RC power switch's first stable reading after boot is a change
  (`current_position` starts -1), so it applies built-in levels before the
  table arrives and is never re-applied. Re-apply at the end of an upload.
- Switch position 0 lost pit mode for a table without 0 mW; negative
  VTX_MAX_POWER wraps to no cap.
- ExpressLRS's `RCE` (value 2, race mode) read as a 2 mW level, selectable
  by switch position 1. And ELRS's sticky race-mode request (set when our
  first, pre-table answer has power index 2, i.e. VTX_POWER 100-399) makes
  it send a non-clearing pit-mode SET mid-upload, which we would save as
  F4 + pit mode. Fix: non-numeric labels below 14 dBm are not powers;
  non-clearing frames during an upload are not adopted.
- VTX_TYPES not honoured by MSP (pre-existing for parameters; this PR
  widened it to the current state, the table and the switch).
- The VTX_FREQ reconcile ran during an upload, saving A1 for an unset
  VTX_FREQ.
- Every MSP_EEPROM_WRITE re-pushed: with a table we refuse, OpenPixelOSD
  re-uploads after each push, a 1 Hz loop.
- The upload timer was refreshed by non-clearing duplicates.
- `declare_device_table()` unsynchronised across the MSP and OSD threads.
- Text: ExpressLRS cannot reach AP (no MSP over CRSF), OpenVTx does not
  "take settings once its EEPROM_WRITE is answered", the timeout comment's
  reasons (OpenVTx polls at 200 ms, HDZero never uploads), "next commit",
  first person in bodies, VTX_FREQ documented `@ReadOnly` but now an
  input, VTX_MAX_POWER's description, a stale header comment.
- Tests: 120 mW phase indistinguishable from the earlier burst; poll guard
  can match a stale reply; emulator should need MSPv2, send EEPROM_WRITE
  once and model race mode; the handshake assertion is met by the
  emulator's own fallbacks; read a band back; the test file's licence.
- `_vtx_reported` not invalidated at the end of an upload.

### Refuted or left

- Codex "clear frame overwrites settings" read `f8157bb45e` alone; fixed
  later in the branch (`ef1a27698e`).
- Codex "switch uses `_power_levels`", "DJI push gated on
  `have_params_changed()`": refuted at head.
- Codex "8-band table is 519 bytes > 512": moot, the buffer is 512/1024.
- Left, pre-existing: Generic MSP ports never push; `AP_VideoTX::init()`
  rounds VTX_POWER to a built-in level and saves it at boot (so 50/150 mW
  set by hand become 25/100 after a reboot; the switch re-apply covers
  switch users); band indices not translated through the VTX's table;
  CRSF's comment vs code; VTX_BAND/CHANNEL parameters index the band
  table unchecked; an incoming 0 mW report is not stored.
- OpenVTx's `SET_DEFAULTS` never ends on any FC: with fix 1 it ends on
  the configured tuning at its own default power and does not follow
  later pushes until it reboots. Only OpenVTx can fix that.
- Undeclared power levels are refused (as Betaflight does); no VTX read
  sends them without a declaration.

## 2026-12-14: fix round 1, rebuilt as `pr-msp-vtx-table-v6` (`dbfe034759`)

18 commits on `a74db4b1e6`: the DisplayPort buffer commit dropped; new
commits "AP_MSP: leave the VTX alone when VTX_TYPES does not allow MSP"
and "AP_VideoTX: document VTX_FREQ as one that can be set"; every other
fix folded into the commit that introduced its problem (cherry-picked
onto the base, no rebase). Four MSP tests pass; on the previous branch's
binary MSPVTXTableReadBack fails at the handshake reply `(4, 4, 3)` (its
own F4 echoed) and MSPVTXTableUpload at VTX_POWER 800 (no switch
re-apply); with only the "ignore non-clearing frames while uploading"
check removed, ReadBack fails with VTX_OPTIONS 1 (race mode saved as
pitmode). Feature-off builds pass. Note: `./waf configure --out X` makes
X the checkout's build dir for later plain `./waf` runs; reconfigure
after.

### Round 2 (Codex audit + cold re-reads of `dbfe034759`)

Audit closed 1, 4, 5, 8, 11, 12, 13, 14; partial 2, 3, 6, 7, 9, 10, 15,
16, 17. Triaged:

- Switch with 8 levels + pitmode: position 0 gives `roundf(0.5)` = 1, so
  pitmode is unreachable. Position 0 is pitmode outright.
- VTX_TYPES: the switch checks the latched provider bit; also check the
  live `is_type_enabled(MSP)`.
- `_device_table` pointer read without the allocation lock: read it under
  the lock.
- The switch re-apply ran on the MSP/OSD thread (races the RC thread) and
  only after a clearing upload (HDZero never clears): move it to
  `AP_VideoTX::update()` (main thread, 2 Hz), once the table's levels
  have stopped changing for a tick. Also orders it after `set_defaults()`.
- `AP_VideoTX::init()` rounds VTX_POWER to a built-in level and saves it,
  so a VTX level such as 250 mW becomes 200 at every boot: round for the
  boot only, and reload the saved value once the VTX's levels are known.
- ExpressLRS race-mode SETs can arrive after the upload has ended (the
  push that releases it is in flight): ignore non-clearing frames until
  the first push burst after an upload has gone out (DisplayPort/DJI);
  check the timeout on SETs too (Generic ports never push).
- An upload's reported power taken through the default levels when its
  own levels never arrived (lost frames): only take it once a level is
  known. Stamp the upload timer only on accepted table messages.
- A non-clearing frame with counts during an upload resized the table
  before being ignored: decide first.
- VTX_FREQ set alone before boot: the upload answer used the default
  band/channel (OpenVTx would latch A1): answer with the band/channel
  that VTX_FREQ selects.
- The reconcile used `_vtx_pushed` as its baseline, which Generic ports
  never refresh: keep its own baseline.
- VTX_BAND/VTX_CHANNEL index `VIDEO_CHANNELS` unchecked (pre-existing,
  new call sites): bound `get_frequency_mhz()`.
- A power label longer than 3 characters ("1000") is stored cut to
  "100" (as betaflight stores it) and was read as 100 mW: only a label
  that fitted counts.
- 1.42 channel 0 with a band: treat as no band/channel.
- Band read-back took the row and the channel count under two locks.
- Test emulator: check the index in each read-back reply.
- Left: an incoming 0 mW report is still not stored (master's
  semantics); band frequencies not used to translate band/channel;
  undeclared power levels refused (betaflight does too);
  `AP_VIDEOTX_ENABLED 0` with MSP VTX 1 does not build (pre-existing).

### Round 2 fixes, now `pr-msp-vtx-table` (`9dbc866a5a`)

20 commits on `a74db4b1e6`. The Claude whole-diff re-review (no
must-fix) added three that the Codex pass did not have: MSP's push path
recorded AP_VideoTX's current state, which SmartAudio, Tramp and CRSF
read to decide whether to send (ARCH-1: those three readers checked, MSP
now records what it sends only when none of them is registered); the
v6 clamp of the power index to the declared count landed on HDZero's
last level, which is 0mW (removed; master sent 4, which HDZero takes as
its lowest); and the text said OpenVTx follows VTX_*, when it takes the
answer given once it has read its table back and nothing more until it
reboots. The reply during an upload now gives VTX_POWER's level once the
VTX's levels are known (and VTX_POWER is set), so OpenVTx at least boots
on VTX_POWER.

Changes beyond the triage list above:

- New commit "AP_VideoTX: give no frequency for a band or channel past
  the table" (bounds `get_frequency_mhz()` for every backend). New commit
  "AP_VideoTX: keep a VTX's own power level in VTX_POWER across a
  reboot" (`init()` rounds with `set()`, `update_for_device_table()`
  calls `_power_mw.load()` once the levels settle).
- The table counts changes to its power levels; `AP_VideoTX::update()`
  acts once they have been unchanged for a tick (2Hz): reload VTX_POWER,
  re-apply the switch. Replaces `reapply_power_switch()` from the MSP
  thread.
- VTX_FREQ reconcile uses `update_band()/update_channel()` against
  AP_VideoTX's current state, as SmartAudio and CRSF do, and the reply
  records current (when MSP records), so Generic ports keep a baseline.
  `_vtx_pushed` is only the push change detector now.
- The post-upload guard counts pushes (`_vtx_table_pushes_to_settle`,
  2), not bursts. First version cleared it at the end of a push burst,
  and each parameter change restarts a burst, so in the test (and for a
  user changing things quickly) VTX frames stayed ignored long after the
  upload; found because the VTX_TYPES phase passed with its gate removed.
- Index check in the emulator's read-back flags a reply carrying the
  expected entry under another index; first version flagged replies to
  earlier requests still in flight, which real ExpressLRS just re-sends.

Results at `v7h`: MSPVTXTableUpload, MSPVTXTableReadBack, MSPVTXConfig,
MSPDisplayPortVTXConfig pass. Each fix reverted alone fails its phase:
in-flight guard -> ExpressLRS deadlocks in SET_RCE_PIT_MODE (the SET
that times the upload out is then taken, re-seeds `_vtx_pushed`, and
nothing is pushed); VTX_TYPES gate -> VTX_BAND 4; position-0 pitmode ->
VTX_OPTIONS stays 0; boot rounding saved -> push stays at index 6
(200mW).

Left, recorded in the PR: a 0mW level reported by the VTX is not saved
(master's semantics); band frequencies from the table do not translate
band/channel; power levels before a declared size are refused (as
betaflight); a non-clearing VTX that uploads levels has its first
report mapped through the default levels (no real device does this:
HDZero uploads no levels, the others clear); `announce_vtx_settings()`
indexes `band_names` with VTX_BAND unchecked (pre-existing);
`AP_VIDEOTX_ENABLED 0` with MSP VTX on does not build (pre-existing).

Also at `9dbc866a5a`: every commit builds (SITL copter); unit tests
test_vtx_device_table 10/10 and test_msp_serial 2/2; feature-off SITL
builds (`AP_MSP_VIDEOTX_ENABLED 0`, and `AP_VIDEOTX_ENABLED 0`) build
with no table symbols; mechanical gate clean but for the diff-size note
(not splitting, per the user); check_branch_conventions passes. Flash
against `a74db4b1e6`: SPEDIXH743 copter +2840, MatekF405 +32 (the
`get_frequency_mhz()` bound used by every backend). With #35191
(`7fefcfb207`) on top (one conflict in `AP_VideoTX::update()`, both
calls kept): SmartAudioVTX, SmartAudio21VTX, TrampVTX and the four MSP
tests pass.

Branches: `pr-msp-vtx-table` is the round-2 head; `-v1`, `-v5`
(the old `pr-msp-vtx-table`, `9995d4b523`) and `-v6` (`dbfe034759`,
reviewed in round 2) are kept for the SHAs cited above. The round-2
changes have not had a cold re-review of their own yet.

## 2026-12-14: opened as draft #35670

Pushed `9dbc866a5a` to `origin/pr-msp-vtx-table` (user grant) and opened
https://github.com/ArduPilot/ardupilot/pull/35670 as a draft with
PR_BODY.md. Not yet: a cold re-review of the round-2 changes, hardware
(SPRacing H7 NF AIO with OpenPixelOSD).

## 2026-12-14: SmartAudio on hardware with #35191 underneath

RPI_UAVFC (COM15) with an analog SmartAudio v2 VTX, on alpha3 plus #35191,
master's `32ffe97233` and `9dbc866a5a` (`5561ddb638`): the VTX was read at
boot, and channel (F2 and back), pit mode off and on, and 25/200/25 mW
were each confirmed by the VTX in 0.3-1.4 s, 106 bytes out and 154 in, the
counts of the 2026-10-28 runs on #32995 alone. The VTX's report was not
saved over unset `VTX_BAND`/`VTX_POWER`. So with both PRs, SmartAudio
behaves as before (tier 1 for SmartAudio; the MSP device table, the
switch and HDZero/OpenPixelOSD are still untested on hardware). The VTX
answers only with `VTX_OPTIONS` bit 4 on RP2350, as before these PRs.
Details: `../32995/bench-2026-12-14.md`.

## 2026-12-14: bot review 1 (REQUEST CHANGES at `9dbc866a5a`), fix round

Report: https://firmware.ardupilot.org/Tools/APReview/DevCallReviews/PRReviews/ardupilot/ardupilot/35670/1.html

| Bot finding | Status at `ed4f9cc4e2` |
|---|---|
| Blocking: 2-3 device levels put switch position 1 on pitmode | RESOLVED: positions 1-5 spread over the positive levels, 0 is pitmode; three-level phase (25/100/400) fails without it |
| Settle push counted before it is sent | RESOLVED: counted after `msp_serial_encode()` succeeds; pushes go on until two are sent (Codex: a short burst could leave the guard on forever) |
| `_power_mw.load()` on every table change | RESOLVED: restore once, from memory (`_boot_power_mw`), only if VTX_POWER is still the rounded value; no storage read (Codex: load() raced a queued save) |
| Change counter on unchanged entries; switch replayed after RCn_OPTION 94 removed | RESOLVED: only a real change counts (unit test); replay only while `find_channel_for_option(VTX_POWER)` finds a channel; phase fails without it |
| Undeclared power levels refused (500 -> 400mW vs master) | DISPUTED: Betaflight refuses them too, no VTX sends them; documented, and check_msp_set_vtx_config now tests the refused sequence |
| `msp_vtx_set_current_configured()` on every report cancels SmartAudio's pending power | RESOLVED: reports recorded field by field whatever else is in use (gating reports instead, as first tried, let `set_defaults()` overwrite a reported setting whose save was still queued; Codex) |
| Minor: `band_names[]` unchecked in the announcement | RESOLVED: bounded, `_band` read once |
| Minor: two MSP ports uploading at once | left (not a real configuration) |
| Minor: MSP_VTX_CONFIG freq from the built-in plan | left, in the PR description |
| Minor: clear=0 HDZero maps through the default levels | left: HDZero uploads no levels, as on master |

Codex cold read of the fix diff also raised: a moved switch (RC9 -> RC10 at
runtime) replays RC9's position (left: `read_6pos_switch()` only reports
debounced changes and cannot be polled; rare); serial passthrough can make
`msp_serial_encode()` report a frame sent (left); a configured SmartAudio
port with no VTX registers a provider (now harmless for reports).

Checks at `f8e01081bf` (same tree as `ed4f9cc4e2`, message rewrapped): four MSP tests pass; reverts fail: settle
guard (VTX_OPTIONS 1), VTX_TYPES (VTX_BAND 4), boot rounding saved
(second boot pushes index 6; one boot no longer shows it since the
restore is from memory, so the test reboots twice), switch spread
(VTX_POWER 25 never reached), unassigned replay (VTX_POWER 400); unit
tests 10/10 and 2/2, every commit building and the feature-off builds
ran at v8c, whose code is identical (v8d changes only the test).
A first attempt at the replay committed three commits with conflict
markers (a loop that committed on conflict); discarded, and every
commit is now grepped for markers.

Force-pushed `ed4f9cc4e2` over `9dbc866a5a` (user grant, lease pinned)
on 2026-12-14; PR #35670 head confirmed, still draft, 20 commits. PR
description on GitHub not yet updated from PR_BODY.md; bot reply drafted
for the user to post.

## 2026-12-14: squashed to 7 commits (`90f0d5a64b`, force-pushed over `ed4f9cc4e2`)

At the user's request (no baseline flight data to keep per-commit), the
20 commits of `ed4f9cc4e2` (kept as `pr-msp-vtx-table-v8`) are now 7,
each built, final tree identical to `ed4f9cc4e2`:

| New | Old commits (position in the 20) |
|---|---|
| `6cb01bd98c` AP_VideoTX: bound band and channel lookups | 2 |
| `045cd3413e` AP_VideoTX: keep the bands and power levels a VTX declares | 1, 3, 6 |
| `2e9fcd4f79` AP_RCTelemetry: CRSF power from default levels | 4 |
| `2ebbff5791` AP_MSP: keep the table an MSP VTX declares and report it | 5, 7, 12, 13, 14 |
| `51b1819995` AP_MSP: keep a VTX's table upload out of VTX_* | 15, 17, 18 |
| `b4efcfcc7f` AP_VideoTX: switch a VTX between its own power levels | 8, 9, 10, 11, 16 |
| `90f0d5a64b` autotest: test MSP VTX table uploads | 19, 20 |

PR description on GitHub updated from PR_BODY.md the same day.

## 2026-12-14: HDZero on hardware (TBS_LUCID_H7)

TBS_LUCID_H7 with an HDZero on SERIAL3 (the DJI port, MSP DisplayPort),
`VTX_ENABLE` 1 and `MSP_OPTIONS` 4 (BTFL symbols: HDZero runs its VTX
handshake only against a BTFL FC). A Crossfire receiver with a TBS VTX on
SERIAL6 also reports a VTX over CRSF. Builds: alpha3 `ba345ce4` and the
test branch `5561ddb6` (alpha3, #35191, master's `32ffe97233`, #35670),
the latter with temporary debug text (`tools/vtx-debug-2026-12-14.patch`).
Headless: what AP sends is seen, not whether the HDZero changed.
First tested at `9dbc866a5a`; the PR was restructured to seven commits at
`90f0d5a64b` the same afternoon (+80/-29 in AP_MSP and AP_VideoTX), and
the HDZero run was repeated on it (branch `tmp/alpha3-vtx-35191-35670-v2`,
`f09ec1c750`, the announcement conflict with #35191 resolved by keeping
#35191's refused-frequency view with #35670's band bound): the same boot
handshake, only MSP registered, and the same pushes (index 2 for 200 mW,
1 for 25 mW, R2 and back to R1 within 2 s, no reverts). Nothing in these
runs calls for a change to #35670.

- Both builds: at boot the HDZero sends one SET_VTX_CONFIG (clear 0,
  table 6/8/3, R1, power index 1) and EEPROM_WRITE; AP takes R1 5658 MHz
  25 mW.
- With the CRSF receiver reporting, AP followed the TBS VTX's R2 and undid
  `VTX_CHANNEL` changes on both builds: two VTXs on one set of `VTX_*`,
  CRSF winning, as `VTX_TYPES` 15 allows.
- With CRSF out (SERIAL6 off, `VTX_TYPES` 8) the test build pushed each
  change within 1.5 s: `VTX_POWER` 200 at index 2 and 25 at index 1,
  `VTX_CHANNEL` 1 as R2 5695 and 0 as R1 5658, the frequency following
  the channel each time, no reverts, and never index 3 (HDZero's 0 mW).

Open (not #35670's; `VTX_TYPES` is on master since `0ab5540f2b`):

- `VTX_TYPES` leak: in one boot with `VTX_TYPES` 8 from the start (a real
  reboot, the bridge reopened the port), CRSF's `update_vtx_params()`
  saved `VTX_FREQ` every ~6 s (caller found from the return address), so
  CRSF was registered as a provider although every `set_provider_enabled()`
  checks `VTX_TYPES`; `VTX_CHANNEL` also flipped within a second with no
  MSP frame and CRSF's frame handlers returning early. Not reproduced: from
  then on the receiver sent nothing valid on SERIAL6 (noise, no RC), with
  or without the battery and after a full power cycle. The debug patch
  logs every registration with its caller.
- `AP_RCProtocol_Backend::configure_vtx()` (DSM and SRXL2 VTX control)
  writes band, channel, power and pit mode with no `VTX_TYPES` check, and
  `VTX_TYPES` has no bit for it (code reading, not exercised).
