AP_VideoTX, AP_MSP: keep the table an MSP VTX declares and its upload out of VTX_*

### Summary

If you use an OpenPixelOSD VTX with MSP VTX control, it ignores every setting the autopilot sends and stays on its boot frequency, and every boot resets VTX_BAND, VTX_CHANNEL, VTX_FREQ and VTX_POWER to R8 5917MHz 25mW. A VTX running OpenVTx's MSP control, which ExpressLRS shares, never gets past its first message. This reports the VTX table the VTX declares, as Betaflight does, so these VTXs take the autopilot's settings, keeps the table in AP_VideoTX so the VTX power switch steps through the VTX's own levels, and stops a VTX's table upload overwriting VTX_*.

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

Testing: MSPVTXTableUpload replays what an OpenPixelOSD VTX sent at power-up, byte for byte from a capture, and steps the power switch through its levels, and through the built-in levels before it has a table; MSPVTXTableReadBack runs the VTX side of OpenVTx's MSP control in Python. Both fail on master and pass here, as do the existing MSP VTX tests, which now also check the reported table. Unit tests cover the table against HDZero's, ExpressLRS's and OpenPixelOSD's power tables and the default levels CRSF uses. Not yet on hardware.

Flash: +2296 bytes on SPEDIXH743 copter; +16 on MatekF405, where MSP VTX control is not built (CRSF and the power switch call the shared code). No parameters are added or changed.

### Description

An MSP VTX compares the table sizes in MSP_VTX_CONFIG with its own. We reported no table, so OpenPixelOSD discarded every reply, and at every boot it sent a table-clearing MSP_SET_VTX_CONFIG and its table. The band and channel in that frame are placeholders (OpenPixelOSD's band and channel counts, ExpressLRS's F4), and we saved them as VTX_*. OpenVTx and ExpressLRS then read each band and power level back, which we did not answer. Power levels were matched against the built-in dBm levels, so OpenPixelOSD's seven mW levels left one level of 65535mW and every VTX_POWER selected its 1mW level.

Now AP_VideoTX holds the table the VTX declares, which MSP reports and reads back, and power levels are taken by index from it: the label when it is a number of mW, otherwise the value as dBm. The VTX power switch steps through those levels rather than the built-in ones. A table-clearing frame no longer changes VTX_*; once the VTX saves its table the configured settings are pushed to it. A frame without the clear flag, as HDZero sends, is still saved as before. VTX_FREQ changed on its own now moves the band and channel, as with SmartAudio and Tramp.

The rest is detail for reviewers and not needed to review the change in outline.

- The table is built only with MSP VTX control and allocated when a VTX first declares one. It has its own semaphore: the MSP or OSD thread writes it and the power switch reads it on the main thread.
- CRSF and MSP each had a copy of the 25/100/400/800mW levels for a VTX that gives an index; AP_VideoTX now has the one copy, with no change in behaviour.
- While a VTX uploads its table we answer MSP_VTX_CONFIG with the settings it reported, as Betaflight would. OpenVTx and ExpressLRS keep the settings in the first answer whose sizes match, which comes before their power levels arrive.
- A DisplayPort port is read every 100ms into a 256 byte buffer, and a table upload is one burst of about 300 bytes (302 from HDZero, 304 from OpenPixelOSD), so its end was usually lost. The buffer is 512 bytes when MSP VTX control is built.
- An upload is also over after a second without a table message, in case its MSP_EEPROM_WRITE is lost, and every MSP_EEPROM_WRITE pushes the settings again.
- Anything may poll MSP_VTX_CONFIG, HDZero does even under SmartAudio, so the parameters are only touched once an MSP VTX has made contact; the test checks a poll before then leaves a VTX_FREQ change alone.
- The OSD's VTX power showed the power at boot; the backend now records what the VTX is on. The DJI backend's push gate compared the parameters with their values at boot, so a setting changed back was never sent.
- The API 1.42 band and channel from the VTX indexed the band table unchecked.
- Band and channel indices are still the standard band order, which every VTX looked at (Betaflight's default A, B, E, F, R, L) shares with ours.
- ExpressLRS receivers with a VTX reach the flight controller by MSP over CRSF, which ArduPilot does not support; this makes the protocol work, not that transport.
