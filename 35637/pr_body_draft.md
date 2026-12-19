### Summary

If you fly aerobatics with a u-blox GPS, its velocity falls behind in hard pulls and EKF3 rejects it as a glitch, though the receiver reports how far off it is in its speed accuracy. The velocity innovation check deliberately leaves that accuracy out, so that a receiver reporting poor accuracy cannot widen what it accepts. With `EK3_OPTIONS` bit 4 set, the check adds it while the IMU shows the vehicle manoeuvring, and only then. The fusion is unchanged. Off by default.

My suspicion is that this is at the heart of GPS/Compass glitches that you get when flying hard acro .

### Classification & Testing (check all that apply and add your own)

- [ ] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested manually, description below (e.g. SITL)
- [ ] Tested on hardware
- [ ] Logs attached
- [x] Logs available on request

Not applicable:
- :x: Non-functional change
- :x: No-binary change
- :x: Infrastructure change (e.g. unit tests, helper scripts)

Testing:

Replayed 112 flights of five quads with u-blox M10 receivers, most of them aerobatic, counting the logged samples where the GPS velocity test ratio reached 1:

| `EK3_GLITCH_RAD` | Option off | Option on |
|---|---|---|
| 0 | 1132 | 93 |
| 25 (default) | 1082 | 105 |

46 of those left are on one quad where the option changes nothing. Velocity against an IMU-integrated reference was unchanged at radius 0, where a failed check is still fused, and the same or slightly better at 25.

In SITL, with its u-blox speed accuracy given in mm/s as NAV-PVT defines it (master's is a tenth of that, fixed separately):
- a GPS velocity error the receiver admits, in a hover, is rejected as with the option off (peak test ratio 1.74 against 1.75 at 5 m/s);
- a step bias on the primary IMU's accel switches lanes as with the option off: 0.58 and 0.37 s at 5 and 10 m/s/s, against 0.58 and 0.38, with no failsafe.

A new `test.Copter.Replay` case replays a hard-acceleration flight with the option off: the test ratio must rise on some samples, fall on none and stay put in steady flight, and the lanes' error scores must not move. It fails with the gate removed, the widening negated or the score widened. A new `test.Plane.EK3GPSHighGLaunchYaw` launches a plane with its compasses 90 degrees out and the option on: its yaw is put right within the first GPS samples, where judging it by the widened ratio left it about 70 degrees out. The check has not flown yet; the deweighting it replaces did (comments).

### Description

While the velocity change the IMU measures, leaking away with a 1.2 s time constant, exceeds 1 m/s, the check's variance gains the square of the speed accuracy the receiver reports, but no more than the square of the horizontal velocity change on each horizontal axis, or of the vertical one on the vertical. It is added only on steps where every axis the check tests holds the GPS's velocity. A lane's health and score, and the check of a plane's yaw against its GPS course after launch, still use the unwidened ratio, so a lane whose IMU shows a false acceleration does not score better for it and a launch does not hide a bad compass.

Parameters: `EK3_OPTIONS` gains bit 4, "Widen GPS velocity check at high g" (`GpsHighGVelCheck`). It is compiled only for boards with more than 1 MB of flash (`EK3_FEATURE_GPS_HIGH_G_VEL_CHECK`, also a build option): 496 bytes on MatekH743, none on MatekF405.

This PR first deweighted GPS velocity in the fusion by an IMU estimate of the lag. That left 374 of the 1132 and made the velocity 1-4% worse in hard pulls on three of the quads, so this replaces it.

#### Detail for reviewers (not needed to review the change in outline)

- A wider corpus of 1,058 logs (copters, 30 planes, aerobatic and support logs), each replayed with the option forced on and off: no replay failed; copters changed primary lane 1,323 times against 1,383 with it off; velocity against GPS outside crashes and divergence was the same on 768 of 812 logs, better by 2% on 21 and worse on 4, the worst 1.02 to 1.12 m/s rms.
- Why gated: adding the reported accuracy always would accept an error the receiver admits in a hover. At 5 m/s in SITL the peak test ratio fell from 1.75 to 0.46; gated, it stays at 1.74.
- The lag is a leaky sum of the IMU's delta velocities rotated by the EKF's attitude, so a velocity reset or correction does not read as a manoeuvre.
- Why a lag model for the gate: a gate on acceleration ends with the pull while the receiver is still furthest out, and the leaky sum decays over its time constant after it. A u-blox M10 lagged 0.45 s in 6 g loops against 0.12 s in steady flight, but the rejections run on past that: a 0.6 s time constant left 226 and 308 in the table above. The SITL IMU fault and hover results were the same at 0.6 and 1.2 s. At 1.2 s the gate was open on 18-63% of armed GPS steps in these flights, adding 0.3-0.6 m/s of reported accuracy.
- 1 m/s: the GPS's error in steady flight was 0.7 m/s at the 90th percentile in these flights.
- A sustained 0.9 m/s/s also opens the gate at 1.2 s. On one quad whose IMU showed a steady 0.4-0.9 m/s/s that the GPS did not, it was open on 12% of the steps where the GPS showed under 0.5 m/s/s for 4 s (0.3% at 0.6 s); on the others 0-2%, apart from one log open throughout at either value.
- The cap limits the widening only where the lag error is the smaller of the two, in gentle manoeuvres: there a receiver reporting a poor accuracy, from jamming or multipath, no longer has all of it added. It costs 4 and 15 of the rejections above (89 and 90 uncapped), and the velocity is unchanged. In a hard pull the lag error is usually the larger, so a receiver reporting 10 m/s still lets an error of about 70 m/s pass the check at the default `EK3_VEL_I_GATE`, each sample fused with the weight that accuracy gives it. A fixed limit on the accuracy was not added: the most one passed sample can move the velocity falls as the reported accuracy rises (the gate grows with it, the gain shrinks with its square). On 92 aerobatic flights the worst accuracy reported was 1.5 m/s at the median and over 5 m/s on three.
- Gating and capping the horizontal and vertical axes separately left 160 rejected samples on the worst quad against 36, as a vertical lag above 1 m/s no longer widened the horizontal axes; halving the horizontal cap so that north and east share it left 73.
- An IMU fault opens its own lane's gate as a manoeuvre does. While the lane score read the widened ratio, that delayed the SITL lane switch from 0.58 to 0.78 s at 5 m/s/s and from 0.38 to 0.58 s at 10; the score now multiplies the ratio back by how much the widening enlarged the variance. The EKF failsafe, and the lane switch Copter and Plane ask for just before it acts, still read the widened ratio.
- What reads the widened GPS velocity test ratio: `getVariances()` (the GCS, XKF4.SV and the EKF failsafe), the innovation check behind `gps_glitching`, and `lastVelPassTime_ms` behind the velocity timeout and dead reckoning. Across the corpus, apart from lane changes, 12 fewer compass switches, 11 fewer at-rest velocity resets and 3 more ground mag anomaly re-alignments moved. The innovation variances reported per source, which a Lua source-selection script reads, are master's.
- The speed accuracy is the newest GPS sample's, as the fusion's GPS velocity noise is on master, while the velocity tested is the delayed sample's. That accuracy is held by an envelope with a 5 s time constant, so after the primary GPS changes from a receiver reporting a poor accuracy, the new one's samples are weighted and, in a manoeuvre, checked with it for some seconds (10 m/s takes 11.5 s to fall below 1 m/s); the other way round, the old receiver's last samples get the new one's for one buffer delay. The check follows the noise the fusion uses rather than keeping an accuracy of its own.
- The check tests its axes together, so nothing is added on a step where external nav supplies an axis, or where the vertical axis tested or fused does not hold a valid GPS vertical velocity.
- A board built without the feature ignores bit 4 but still logs it, so a log from one with the bit set replays with the option applied.
- Unrelated to this change, the `EK3_GLITCH_RAD <= 0` path scales `varInnovVelPos` by the test ratio, but the fusion recomputes it as `P + R_OBS` before the gain, so that path does not bound the update.
- Also unrelated: GPS vertical velocity is chosen on the newest sample's validity but fused from the delayed sample, so for one buffer delay after a receiver starts reporting it a placeholder is fused. The option adds nothing on such a step.

