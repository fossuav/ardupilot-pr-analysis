### Summary

If you change the channel of a SmartAudio, Tramp or CRSF video transmitter, the change can fail to stick. A Tramp VTX that misses the command to leave pit mode is given up on and stays dark. A SmartAudio VTX that refuses a channel is sent it forever, and no power change gets through. A VTX that was moved with its own button, or missed the change while starting up, can have its channel saved over yours.

The autopilot now keeps sending a change until the VTX reports that it has made it. A SmartAudio or Tramp VTX that keeps answering without making it gets one warning, and is left alone until you select something else or it is restarted.

This is a smaller alternative to #35191 and builds on its tests.

### Classification & Testing (check all that apply and add your own)

- [x] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested manually, description below (e.g. SITL)
- [x] Tested on hardware
- [ ] Logs attached
- [ ] Logs available on request

Not applicable:
- :x: Non-functional change
- :x: No-binary change
- :x: Infrastructure change (e.g. unit tests, helper scripts)

Testing:

29 new Copter autotests run against simulated SmartAudio 1.0, 2.0 and 2.1, Tramp, CRSF and MSP VTXs that take, refuse, miss and misreport changes, go silent, or are moved by hand.

On a TBS Lucid H7, a Tramp VTX and an AKK TX3000AC (SmartAudio 2.0, with a Crossfire receiver) made the channel, power and pit mode changes that they were sent, and those selected while they were off. The AKK made 36 of 36 channel changes, against 21 of 24 on master.

A VTX controlled over CRSF has not been tested on hardware.

| Copter flash, against master | MatekF405 | Durandal |
|---|---|---|
| #35191 | +2484 | +2116 |
| this PR | +776 | +660 |

### Description

AP_VideoTX works out what the VTX still needs by comparing the settings with what it last reported, and gives the changes to the backend one at a time. SmartAudio, Tramp and CRSF only translate them into their protocol. What you have changed is told from the channel and power last acted on, not from what the VTX reports.

The options, the tuning (band, channel and frequency) and the power are each in one of these states. They take turns, so one that is refused or unanswered does not hold back the others.

```mermaid
stateDiagram-v2
    state "VTX not found" as NotFound
    state "MATCHED: the VTX reports what is configured" as Matched
    state "NEEDED: the VTX reports something else" as Needed
    state "SENT: not answered yet" as Sent
    state "REFUSED: not sent, and the user is warned" as Refused
    [*] --> NotFound
    NotFound --> Matched: first status, as configured
    NotFound --> Needed: first status, not as configured
    Matched --> Needed: user changes it, or the VTX reports another
    Needed --> Matched: VTX reports it, or user changes it back
    Needed --> Sent: its turn comes
    Sent --> Sent: no answer, so sent again
    Sent --> Matched: answered, and made
    Sent --> Needed: answered, but not made
    Needed --> Refused: 20 answers without it, or it cannot be made
    Refused --> Needed: user selects another, or the VTX is unlocked or may have restarted
    Refused --> Matched: VTX reports it
```

There is no state variable. The state is worked out each time from the settings, the last report and what is below.

| State | In the code | What is sent |
|---|---|---|
| VTX not found | `_defaults_set` is false | nothing |
| MATCHED | `update_options()`, `update_tuning()` or `update_power()` is false | nothing |
| NEEDED | the same is true | the change, when its turn comes in `next_change()` |
| SENT | its bit in `_unconfirmed` is set | the change again at its next turn, even if you have changed it back |
| REFUSED | its `_attempts` is `REFUSED` | nothing, except a change of pit mode |

Options are given 60 answers rather than 20. A change of power waits while the VTX is in pit mode, and a Tramp VTX in race lock is only sent options.

| Backend | Runs in | What counts as an answer | Can be REFUSED |
|---|---|---|---|
| SmartAudio | its own thread | the reply to the command, and then the settings it asks for | yes |
| Tramp | main loop | the next status, which it asks for 200ms after a command | yes |
| CRSF | RC input thread | the next status, which it cannot ask for | only a channel that does not exist |
| MSP | as before | none, so it does not use this and sends all of the settings when one changes | no |

Also fixed:

- A channel changed while the VTX is not powered was put back at the next boot.
- 5880MHz is both F8 and R7. A VTX on R7 was taken to be on F8 and retuned forever.
- SmartAudio 1.0 was sent 200mW when 100mW was selected.
- SmartAudio SET_FREQUENCY replies are big-endian, and in channel mode the frequency in the settings is not the one the VTX is on.
- VTX_TYPES was not checked by Tramp, SmartAudio and the MSP settings messages.
- A Spektrum pit mode change cleared the other VTX_OPTIONS.
- VTX_POWER 0 was sent to SmartAudio 2.0 as level 15, which is the AKK's highest power.
- What a Crossfire receiver reported was taken for the state of a SmartAudio VTX. CRSF is not used once one has answered SmartAudio or Tramp.
- The AKK ignores the channel that it had before it was set with a frequency, so it is sent the frequency instead.
- The Tramp baud rate was only adjusted until the VTX was found.

#### Detail for reviewers, not needed to review the change in outline

More on the testing:

- The AKK made most changes within 0.7s. The slowest took 7.3s, as it sometimes does not answer for several seconds after a channel change. On master the three that were not made went back to the old channel.
- The Tramp VTX's clock is 1-2% slow, and at 9600 baud it can lose most of its replies. With the baud rate only adjusted until a VTX is found, as on master, it was found 2.3s to 8.7s after boot, once not within 8.8s, and 3 of 28 channel changes took over 4s. It is now found within 2s, and all of 24 changes took 0.6s or less.
- The receiver reported R1 in pit mode every 30s, with the AKK in use on another channel.
- The states in the diagram were logged through all of the VTX autotests and every change of state drawn was seen. The only others were a channel that cannot be made going straight to REFUSED.
- A CRSF VTX on its own serial port was checked in SITL with a patch, as SITL opens that port before the parameters are loaded.

What users will see change:

- A power the VTX does not have is rounded down to the nearest one it has, or raised to its lowest, as VTX_POWER is documented, and VTX_POWER is left as set. It used to be reset to the power the VTX was on and saved. On CRSF it is still changed to one of the protocol's levels.
- A Tramp VTX that is moved with its button is put back on the configured channel and power. SmartAudio is only asked for its settings around a change, as before, so it is put back at the next one.
- VTX_FREQ is derived from the band and channel, so they win when the saved values disagree.

What may look wrong without the reason:

- A refusal is 20 changes that the VTX has answered without making, which takes about 10s. One that does not answer has not refused anything, and after 3 lost requests in a row it may have been restarted and is sent everything again. So a VTX powered up late is still configured. SmartAudio only looks for a VTX it has not found yet while disarmed, as before.
- A CRSF receiver may answer for a VTX that is off and cannot be asked whether it is there, so a change is never taken to be refused and is sent until it is made, as before.
- Pit mode is never given up on, as there may be no video until the VTX leaves it. If the VTX refuses to enter it, the power is only lowered while it is selected.
- A change is sent again until the VTX answers, even if it has been changed back, as the VTX may have made it.
- The first time a VTX is found with nothing set, its settings are saved, as before. Band, channel and frequency now count as one setting: R1 has the default channel, so it looked unset and took the VTX's.
- Only the backend in control calls next_change(), from one thread. Settings and selections written by another are read once and compared again on the next pass.

Not changed here:

- The SmartAudio unlock bit, which #35405 does.
- Two transports controlling one VTX is what VTX_TYPES is for, and only CRSF with SmartAudio or Tramp is handled.
- A power level above the four that SmartAudio 2.0 has, selected with the VTX's button, is not recognised and the power shown is the last one known.
- The SmartAudio baud rate is still changed while a VTX does not answer. The AKK was usually on its settings within 1s of being powered up again, but it took up to 21s.


