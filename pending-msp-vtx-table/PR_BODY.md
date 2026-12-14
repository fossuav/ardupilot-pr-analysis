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

Testing: MSPVTXTableUpload replays what an OpenPixelOSD VTX sent at power-up, byte for byte from a capture, and steps the power switch through the built-in levels before the upload and the VTX's own after it. MSPVTXTableReadBack runs ExpressLRS's MSP VTX state machine (ported from OpenVTx), race mode request included, over a serial port. Both fail on master and pass here, as do the existing MSP VTX tests, which now also check the reported table, and #35191's SmartAudio and Tramp tests with both applied. Unit tests cover the table against HDZero's, ExpressLRS's and OpenPixelOSD's power tables and the default levels CRSF uses. Not yet on hardware.

Flash: FLASH_H7 on SPEDIXH743 copter; FLASH_F4 on MatekF405, where MSP VTX control is not built. No parameters are added; VTX_FREQ is no longer documented read-only.

### Description

An MSP VTX compares the table sizes in MSP_VTX_CONFIG with its own. No table was reported, so OpenPixelOSD discarded every reply, and at every boot it sent a table-clearing MSP_SET_VTX_CONFIG and its table. The band and channel in that frame are placeholders (OpenPixelOSD's band and channel counts, OpenVTx's F4), and they were saved as VTX_*. OpenVTx then reads each band and power level back, which was not answered. Power levels were matched against the built-in dBm levels, so OpenPixelOSD's seven mW levels left one level of 65535mW and every VTX_POWER selected its 1mW level.

Now AP_VideoTX holds the table the VTX declares, which MSP reports and reads back, and power levels are taken by index from it: the label when it is a number of mW, otherwise the value as dBm. The VTX power switch steps through pitmode and those levels rather than the built-in ones. A table-clearing frame no longer changes VTX_*; the VTX is answered with the configured band and channel while it uploads, and once it saves its table the configured settings are pushed to it. A frame without the clear flag, as HDZero sends, is still saved as before. VTX_FREQ changed on its own now moves the band and channel, as with SmartAudio and Tramp, and MSP now honours VTX_TYPES.

The rest is detail for reviewers and not needed to review the change in outline.

- The table is built only with MSP VTX control and allocated when a VTX first declares one. It has its own semaphore: the MSP or OSD thread writes it and the power switch reads it on the main thread.
- CRSF and MSP each had a copy of the 25/100/400/800mW levels for a VTX that gives an index; AP_VideoTX now has the one copy, with no change in behaviour. They are also used until any of a VTX's own levels is known: HDZero declares its table in the same frame as its power.
- A power asked for never selects a 0mW level, which turns HDZero's RF off, and a level whose label is not a number and whose value is below 14dBm is not a power (ExpressLRS gives race mode as 2).
- While a VTX uploads its table it is answered with the configured band and channel and the power level it reported, since its levels are not known yet. OpenVTx keeps that answer: after an upload it waits for an MSP_SET_VTX_CONFIG frame that no flight controller sends, so it stays on the configured channel at its own default power until it reboots. Only OpenVTx can change that.
- A frame without the clear flag during an upload is the VTX setting itself up, and is ignored: ExpressLRS asks for race mode that way when the first answer's power index is its race mode one.
- An upload is also over after a second without a clearing frame or table message, in case its MSP_EEPROM_WRITE is lost.
- The switch is read soon after boot, before the VTX declares its levels, so its position is applied again once they are known.
- Anything may poll MSP_VTX_CONFIG, so the parameters are only touched once an MSP VTX has made contact. With a SmartAudio or Tramp VTX and an MSP device such as HDZero, leaving MSP out of VTX_TYPES keeps MSP away from them.
- The OSD's VTX power showed the power at boot; the backend now records what the VTX is on. The DJI backend's push gate compared the parameters with their values at boot, so a setting changed back was never sent.
- The API 1.42 band and channel from the VTX indexed the band table unchecked.
- Band and channel indices are still the standard band order, which every VTX looked at (Betaflight's default A, B, E, F, R, L) shares with ours. A Generic MSP port still never pushes, so a VTX that waits for pushes needs a DisplayPort port.
- ExpressLRS receivers with a VTX reach the flight controller by MSP over CRSF, which ArduPilot does not support; the test runs its state machine over a serial port, as OpenVTx connects.
