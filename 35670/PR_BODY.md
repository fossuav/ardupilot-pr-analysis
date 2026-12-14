AP_VideoTX, AP_MSP: keep the table an MSP VTX declares and its upload out of VTX_*

### Summary

If you use an OpenPixelOSD VTX with MSP VTX control, it ignores every setting the autopilot sends and stays on its boot frequency, and every boot resets VTX_BAND, VTX_CHANNEL, VTX_FREQ and VTX_POWER to R8 5917MHz 25mW. A VTX running OpenVTx's MSP control never gets past its first message. This reports the VTX table the VTX declares, as Betaflight does, so these VTXs take the autopilot's settings, keeps the table in AP_VideoTX so the VTX power switch steps through the VTX's own levels, and stops a VTX's table upload overwriting VTX_*.

### Classification & Testing (check all that apply and add your own)

- [ ] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [ ] Tested manually, description below (e.g. SITL)
- [ ] Tested on hardware
- [ ] Logs attached
- [ ] Logs available on request

Not applicable:
- :x: Non-functional change
- :x: No-binary change
- :x: Infrastructure change (e.g. unit tests, helper scripts)

Testing: MSPVTXTableUpload replays an OpenPixelOSD VTX's power-up upload, byte for byte from a capture, steps the power switch through the built-in and then the VTX's own levels, and reboots to check VTX_POWER keeps a level only the VTX has. MSPVTXTableReadBack runs ExpressLRS's MSP VTX state machine, race mode requests included, over a serial port. Both fail on master and pass here, and each phase that checks a later fix fails with that fix reverted. The existing MSP VTX tests pass and now check the reported table, as do #35191's SmartAudio and Tramp tests with both applied. Unit tests cover HDZero's, ExpressLRS's and OpenPixelOSD's power tables. Not yet on hardware.

Flash: +2840 bytes on SPEDIXH743 copter; +32 on MatekF405, where MSP VTX control is not built (the band and channel bounds every backend uses). No parameters are added; VTX_FREQ is no longer documented read-only.

### Description

An MSP VTX compares the table sizes in MSP_VTX_CONFIG with its own. No table was reported, so OpenPixelOSD discarded every reply, and at every boot it sent a table-clearing MSP_SET_VTX_CONFIG and its table. The band and channel in that frame are placeholders (OpenPixelOSD's band and channel counts, OpenVTx's F4), and they were saved as VTX_*. OpenVTx then reads each band and power level back, which was not answered. Power levels were matched against the built-in dBm levels, so OpenPixelOSD's seven mW levels left one level of 65535mW and every VTX_POWER selected its 1mW level.

Now AP_VideoTX holds the table the VTX declares, which MSP reports and reads back, and power levels are taken by index from it. The power switch steps through pitmode and those levels. A table-clearing frame no longer changes VTX_*: the VTX is answered with the configured settings while it uploads, and pushed them once it saves its table. A frame without the clear flag, as HDZero sends, is saved as before. VTX_FREQ changed on its own now moves the band and channel, and MSP now honours VTX_TYPES.

The rest is detail for reviewers and not needed to review the change in outline.

- The table is built only with MSP VTX control and allocated when a VTX first declares one. It has its own semaphore: the MSP or OSD thread writes it and the power switch reads it on the main thread.
- CRSF and MSP each had a copy of the 25/100/400/800mW levels for a VTX that gives an index; AP_VideoTX now has the one copy, with no change in behaviour. They are also used until any of a VTX's own levels is known, which for HDZero is never: it declares the size of its table but uploads no levels. An index past the declared levels is not clamped to the last one, which on HDZero is 0mW.
- A power asked for never selects a 0mW level, which turns HDZero's RF off, and a level whose label is not a number and whose value is below 14dBm is not a power (ExpressLRS gives race mode as 2). A label longer than three characters is stored cut, as Betaflight stores it, and is not read as the power.
- While a VTX uploads its table it is answered with the configured band and channel, and with VTX_POWER's level once its levels are known; before then, or with VTX_POWER unset, with the level it reported. An unset VTX_POWER then follows that level, as Betaflight keeps the power in a clearing frame (1mW for OpenPixelOSD).
- OpenVTx takes that answer once it has read its table back, then waits for an MSP_SET_VTX_CONFIG frame no flight controller sends, so it takes nothing more until it reboots and uploads again. It runs on VTX_BAND, VTX_CHANNEL and VTX_POWER as they were at boot, and later changes, the power switch included, do not reach it. Only OpenVTx can change that.
- A frame without the clear flag during an upload is the VTX setting itself up, and is ignored: ExpressLRS asks for race mode that way, repeating it until it is pushed the configured settings, so this goes on until the push after that, a second later. A push the port had no room for does not count, and the pushes go on until two have gone out.
- An upload is also over after a second without a clearing frame or table message, in case its MSP_EEPROM_WRITE is lost. That is checked on every VTX config message as well as at the push slot, as a Generic MSP port never pushes.
- The switch puts pitmode at position 0 and spreads the VTX's allowed levels over positions 1 to 5, least powerful at 1; the built-in levels' spread would put a three-level VTX's position 1 on pitmode too. It is read soon after boot, before the VTX declares its levels, so its position is applied again, on the main thread, once they stop changing, if the switch is still assigned. Only a real change to a level counts.
- AP_VideoTX::init() rounds VTX_POWER to a built-in level, and saved it, so a level only the VTX has (OpenPixelOSD's 250mW) became 200mW at the next boot. The rounding is now for the boot only, and the saved value is restored when the VTX's levels are first known, unless VTX_POWER has been changed since.
- Anything may poll MSP_VTX_CONFIG, so the parameters are only touched once an MSP VTX has made contact. Until then a VTX_FREQ set on its own is answered with its band and channel. VTX_FREQ and VTX_BAND/VTX_CHANNEL are brought into step against what the VTX is on, as SmartAudio and CRSF do. With a SmartAudio or Tramp VTX and an MSP device such as HDZero, leaving MSP out of VTX_TYPES keeps MSP away from them.
- The OSD's VTX power showed the power at boot; the backend now records what the VTX is on. SmartAudio, Tramp and CRSF send a change only while the parameters differ from what is recorded, and they read the VTX back themselves, so MSP does not record what it sends while one of them is in use, and records what the VTX reports field by field, so a band report leaves their pending power change alone. The DJI backend's push gate compared the parameters with their values at boot, so a setting changed back was never sent.
- The API 1.42 band and channel from the VTX, and VTX_BAND and VTX_CHANNEL in every backend's frequency lookup and the VTX announcement's band name, indexed the band table unchecked.
- Power levels sent without a table size declared first are refused, as Betaflight refuses them; master took them. No VTX looked at does that (OpenVTx, ExpressLRS and OpenPixelOSD clear first, HDZero uploads no levels), and a test checks they are refused.
- Left as before: a VTX reporting its 0mW level is not saved into VTX_POWER, and band and channel indices are the standard band order, which every VTX looked at (Betaflight's default A, B, E, F, R, L) shares with ours. A Generic MSP port still never pushes, so a VTX that waits for pushes needs a DisplayPort port.
- ExpressLRS receivers with a VTX reach the flight controller by MSP over CRSF, which ArduPilot does not pass to AP_MSP; the test runs its state machine over a serial port, as OpenVTx connects.
