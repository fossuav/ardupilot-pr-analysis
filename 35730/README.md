# PR #35730 - Work out what a VTX needs in one place (AP_VideoTX, AP_RCTelemetry, AP_MSP, AP_RCProtocol)

Opened 2026-12-17 from `andyp1per:pr-vtx-sticky-changes`, off master
`209b64a354`. Head `985eb09f01`, 11 commits, squashed on 2026-12-18 from
`3592a166b8` (22 commits, same content). A smaller alternative to
#35191 (j-w9, head `36f307db8a`), whose branch it started from and whose
tests it builds on. `PR_BODY.md` is the description, `COMMENT.md` the
comment left on #35191.

> **Read this before changing the code.** Several changes that look right
> from source were tried and measured or traced worse. They are in
> "Measured and rejected". The bench VTXs also have quirks that the
> simulated ones did not, under "Bench".

## Status (one line)

Open; bench tested with a Tramp and a SmartAudio VTX at `28ba41a746`, not
with one that is controlled over CRSF, and not flown. The review bot gave
COMMENT on `28ba41a746`, `a16a53ba15`, `3592a166b8` and `985eb09f01`,
nothing left that it calls should-fix. All 115 checks passed on the first
three.

## Why #35191 was redesigned

Every backend worked out what the user had changed by comparing the
parameters with what the VTX last reported. That cannot tell a user's
change from a VTX that has not moved yet, was moved with its buttons, or
refused, so each bug found added state to tell them apart. Closing the
review bot's eight open items on that design passed its tests, and an
independent review of the result found five new defects in the fixes.

Now AP_VideoTX remembers the band and channel last taken up, and a
difference from those is the user's change whatever the VTX reports.
`next_change()` is the one place that works out what the VTX still needs,
for SmartAudio, Tramp and CRSF, which only translate it. Changes are taken
in turn. A refusal is 20 changes that the VTX has answered without making.
The states are drawn in the description and written out above the class in
`AP_VideoTX.h`. The drawing was checked against a build that logged each
change of state in 28 tests: all of those drawn were seen. The two others,
MATCHED and SENT straight to REFUSED, are a channel that does not exist and
one outside a Tramp VTX's range.

## Flash (measured builds, GCC 10.2.1, copter, against `209b64a354`)

| | MatekF405 | Durandal |
|---|---|---|
| #35191 at `36f307db8a` (its CI size table) | +2484 | +2116 |
| `b449f06d3c`, before the bench | +536 | +432 |
| `28ba41a746` | +776 | +660 |
| `a16a53ba15` | +756 | +640 |
| `3592a166b8` | +736 | +624 |

`AP_VideoTX`, `AP_SmartAudio` and `AP_Tramp` are embedded in `AP_Vehicle`.
If together they grow, members of `Copter` move past the short instruction
offsets: 4 bytes cost about 220 bytes of unrelated code on the F405.

## SITL (tier 2, against simulated VTXs)

29 new tests, run with the three existing MSP and CRSF ones: 32 of 32 pass
on the content of `28ba41a746`. Each fix was seen to fail its test without
it, except where said below. In SITL neither the simulated VTX nor the test
can see the baud rate, so `TrampVTXBaudRate` only shows that the VTX is
looked for again. The steps themselves were seen on the bench.

`crsf_vtx_first_found_test.py` is for a CRSF VTX on its own serial port.
SITL opens that port before the parameters are loaded, so it needs the patch
described in the file and is not in the PR.

## Bench, 2026-12-17: Tramp VTX, TBS Lucid H7, SERIAL8

25mW unless said. On `b449f06d3c`, with builds that also sent what the VTX
reported to the GCS:

- Found and announced within 1s of boot. Channels, 100 and 200mW, pit mode
  and a power change made in pit mode all took one command each on a clean
  link.
- 500mW is refused by this VTX: sent 20 times, one warning, VTX_POWER left
  as set.
- F8 and R7 told apart. 1080MHz rejected without being sent.
- VTX powered off, channel changed, VTX powered on: on the new channel at
  its first answer. No garbled bytes at all while it was off or starting.

### Its baud rate

Its clock is 1-2% slow. Held at 9600 it answered 0 of 17 queries, at 9480 20
of 20 and at 9360 21 of 21. The rate was only adjusted until the VTX was
found, on master too, and one good reply at 9600 kept it there. Resending is
not the cause: commands were answered as often as queries at a good rate, in
80ms.

With the rate left to the driver, 7 boots each:

| | `b449f06d3c` | with the first version of the fix |
|---|---|---|
| found after boot | 2.3 to 8.7s, once not in 8.8s | 0.9 to 1.4s |
| channel changes over 4s | 3 of 28 | 0 of 28, worst 0.6s |

The fix as pushed counts queries and not garbled bytes while it is looking.
It gave 6 boots and 24 changes, none over 0.6s, and came back from 10080,
9840, 9720 and 9600 in 5.2s or less, making the change that was waiting. On
`28ba41a746`, 5 boots found it 1.3 to 1.4s after startup and 20 changes all
took 0.6s; 100, 200 and 25mW, the refusal of 500mW, pit mode and F8 against
R7 were as before.

### Do not compare builds across reboots on this link

Master and `b449f06d3c` at a forced 9600, as separate builds flashed in
turn, gave medians of 2.6s and 4.7s (p=0.0008, 75 and 73 changes), which
looked like a regression. Both ways of sending in one build, alternated in
one boot, gave 4.1s and 2.9s (p=0.36, 40 each). Hypothesis, not proven: the
link changes between boots by as much as the difference.

## Bench, 2026-12-17: AKK TX3000AC (SmartAudio 2.0), second Lucid H7, SERIAL4

With a TBS Crossfire receiver on the RC port. RELAY4 feeds this VTX, so it
was power cycled from a script.

Found here and fixed, each with a test that fails without the fix:

- VTX_POWER 0 was sent as level 15, which this VTX takes as its highest. It
  went to level 5 and restarted. Master has the same code (read, not run).
  On CRSF the same was a regression of ours: master rounds 0 up to 25mW.
- The receiver reports R1 in pit mode every 30s, flagged as available, with
  the AKK on another channel. That was taken for the AKK's state, and
  through CRSF's rounding it could save VTX_POWER. Whether a VTX is or was
  connected to the receiver is not known. CRSF is now not used once a VTX
  has answered SmartAudio or Tramp.
- SET_CHANNEL is answered but ignored for the channel that the VTX still
  remembers while it is on a frequency. In that state only, channel and
  frequency are sent by turns.

| | master `209b64a354` | this PR |
|---|---|---|
| channel changes made | 21 of 24 | 36 of 36 |

The PR's were on `d27062b053`, whose SmartAudio code is that of
`28ba41a746`. Master's three went back to the old channel. The PR's slowest
took 7.3s: the VTX stops answering for 2 to 9s after some commands. At rest
it missed one of about 125 polls, so it is not the link. Channel and 0mW
changed together: on the channel within 3.5s, 42 of 42.

Power cycled with a change waiting, 8 of 8 were made in 0.1 to 5.6s on
`6ffbfc2b69`. An earlier build took 21.5s once. Holding the baud rate while
the VTX does not answer, 12 cycles all took 0.7s or less, against 5 of 12
that took 1.2 to 5.2s with it being changed as now. Left alone, see below.

Stack of the SmartAudio thread, read from the board: 384 of 1208 bytes free
after refusals, pit mode and channel changes.

## Measured and rejected

| change | argument for | result | why rejected |
|---|---|---|---|
| Patch #35191's design item by item | smallest diff to a reviewed PR | every test passed, then a cold review found five new defects | it did not converge |
| Leave a VTX where it was, with a warning, if it does not have the power | never changes what was not asked for | five review findings in a row, two of them a VTX left at 800mW when it was turned down | a power is rounded down, as VTX_POWER is documented |
| Take a SmartAudio level that is not known as 0mW | it is not the configured one | a reduction is not sent if pit mode has been refused (SITL) | made the dangerous case worse |
| Take it as 1000mW | it is above the known ones | matches VTX_POWER 1000 and so is left at full power; saved if VTX_POWER was not set (traced) | same; ignored as on master |
| Keep CRSF out by the serial port setting | does not depend on what starts first | shuts out a VTX behind the receiver on 12 boards that have a SmartAudio or Tramp port by default | decided by who answers |
| Swap channel and frequency on every answer | simple, and 72 of 72 on the bench in an earlier form | the answer to a power sent in between swaps it back, and the channel is refused (SITL) | told from the channel the VTX reports |
| Count a garbled reply and its query while looking for a Tramp VTX | gets to the next rate sooner | could stop for good at a rate where the VTX is silent | only queries are counted while looking |
| Hold the SmartAudio baud rate while the VTX does not answer | 12 of 12 power cycles in 0.7s | better | not done here: it needs a way to tell a drifted clock from a VTX that is off, and it does recover |

## Review findings not acted on

From independent local reviews, so that they are not worked out again:

- A Tramp command echo that is delayed 200ms and split in two five times
  running, with a silent VTX, starts a search. It cannot come from a wire.
- Tramp replies of under 16 bytes, or garbled into a command code, do not
  count towards a search. As before.
- A SmartAudio VTX that refuses frequencies but takes channels is not sent
  the channel. Same on master.
- `_types` is written from two threads without a lock. It needs VTXs on two
  transports to be found at the same instant.
- A CRSF power under 25mW is saved as 25mW. Same on master, and a VTX that
  only has levels would otherwise be sent it for ever.
- A CRSF report that arrives before a SmartAudio or Tramp VTX has answered is
  used, and fills in settings that were never set. Same on master.
- A CRSF channel selected and reported before the next telemetry slot was
  said to be reverted by a later change back. Fixed on tracing alone: 8
  timings on the unfixed build did not reproduce it, so it has no test.

The last local review of the code asked for changes. Its Tramp finding was
fixed in `28ba41a746`, and the rest are in this list.

### AP-Review, 2026-12-17, on `28ba41a746`: COMMENT

Fixed in `5d00bfc492`, after the bench tests, so it has only run in SITL:
what CRSF had learned of the power levels was kept when SmartAudio took
over. After a 20dBm report, 200mW was sent as the lowest level.
`SmartAudioVTXOrCRSF` fails without it. The comment about a VTX moved with
its button was corrected with it.

Answered and left: a reply clears every unconfirmed change, which the
settings that follow it put right; two SmartAudio 2.1 levels that are not
standard; the unlock bit (#35405); short Tramp replies; MSP and SmartAudio
VTXs together; VTX_POWER written between next_change() and its being read.

### AP-Review, 2026-12-17, on `a16a53ba15`: COMMENT

It accepted the answers above. Fixed in `a2042e3b60`, SITL only: after the
VTX had reported 20 and then 23dBm, a CRSF power of 300mW was sent as level
15, its highest, as the level was read from the table that the reports
change. On master only exactly 200mW did that; the rounding widened it.
CRSF now has its own level for each power. `CRSFVTXPower` fails without it,
with the VTX at 29dBm. The takeover from CRSF is one write in `55cd50c745`.

Answered and left: two SmartAudio 2.1 powers that are not standard (see
Decided); powers learned while VTX_ENABLE is 0; settings that were never set
taken from the first CRSF report, as on master.

### AP-Review, 2026-12-18, on `3592a166b8`: COMMENT

It accepted the answers above, and found nothing that it calls should-fix.
Left, on Andy's word that CRSF VTX control is all but deprecated by TBS, so
it is only kept from getting worse than master:

- Low: CRSF level 1 is both 100 and 200mW, and level 2 both 400 and 500mW.
  On a VTX that only takes levels, 150 or 450mW is sent for ever once it
  reports the other power. Master does that for exactly 100 and 400mW and
  sends nothing for 150 or 450, so this is the same fault on two more
  values. Fixing it needs what CRSF levels mean settled, and the code does
  not agree with itself on that (`process_vtx_frame()` against the
  `VTXFrame` comment).
- Minor: a CRSF report in the few instructions between the table reset and
  the store at a takeover. Master lets both transports in at all times.
- Minor: CRSF saves its rounded power to VTX_POWER, as master does.

### AP-Review, 2026-12-18, on `985eb09f01`: COMMENT

The squash, with the same tree. Left on Andy's word, not worth fixing
(inspection only, not run):

- Low: a VTX that refused pit mode 60 times and then takes it without
  answering, as pit mode is turned off, is not sent the exit until its
  status shows pit mode: Tramp asks every second, SmartAudio while one is
  due. The suggested fix is to persist while the OPTIONS bit is unconfirmed.
- Minor: with the channel and pit mode both refused and only the status
  after each pit command lost, the channel is resent with no warning.

## Decided

- 2026-12-17, Andy: settings the user has not made are stored when the VTX
  is first found, as on master. #35191 had made them follow the VTX for that
  boot only. The fault that addressed, R1 coming back as R4, was band and
  channel being stored separately: channel 0 is the default, so it looked
  unset. They are now one setting.
- 2026-12-17, Andy: a VTX that is certainly connected and refuses a change is
  not sent it for ever. One that is powered up separately must still be
  configured, so only answered attempts count, and 3 lost requests in a row
  mean that it may have been restarted and everything is sent again. This
  replaces the endless power retry that #35191 took from #34379.
- Pit mode is the exception and is never given up on, as there may be no
  video.
- CRSF is never taken to have refused a change: the receiver may answer for a
  VTX that is off, and nothing can be asked that would show a restart.
- 2026-12-18, Andy: CRSF VTX control is all but deprecated by TBS. Keep it
  from getting worse than master, and no more.
- 2026-12-17, Andy: no second custom power slot. A SmartAudio 2.1 VTX that
  lists two powers that are not standard keeps only the last, so a power
  below it can be rounded up to it. AP-Review raised it twice as should-fix.
  Keeping the lowest instead loses the one that the VTX is on.

## Left

- A VTX that is controlled over CRSF has not been tested on hardware.
- A SmartAudio power level above the four that the protocol has, selected
  with the VTX's button, is not recognised. Same on master.
- SmartAudio is not polled while idle, so a VTX moved with its button is put
  right at the next change. Same on master.
- A SmartAudio 2.1 VTX with more than one power that is not standard only has
  the last one kept.
- #35670 (`35670/`) conflicts with this and calls
  `update_configured_frequency()` and `update_configured_channel_and_band()`,
  which are removed here.

## Reproduce

SITL: `Tools/autotest/autotest.py test.Copter.SmartAudioVTX` and the others
whose names contain VTX.

Bench: set `SERIALn_PROTOCOL` to 37 (SmartAudio) or 44 (Tramp, with
`SERIALn_OPTIONS` 4) and `VTX_ENABLE` to 1. Set `VTX_CHANNEL` over MAVLink
and time the "VTX: R3 5732MHz" text, which is sent once the VTX has reported
all that was asked for. With `VTX_POWER` 0 that is about 10s after the
channel is made. Keep the power at 200mW or below.

## Local branches

Working commits behind the folded ones, on Andy's machine only:
`pre-squash/pr-vtx-sticky-changes-20261217-1201` (`ed85975a2d`, 44 commits),
`-final` (`eec7441c7b`), `-hardware` (`7fbb80f0b8`, the content of
`28ba41a746`) and `-review3` (`3592a166b8`, the 22 commits behind
`985eb09f01`).
