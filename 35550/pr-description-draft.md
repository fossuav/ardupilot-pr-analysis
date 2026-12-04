### Summary

1 MB boards are out of flash, and EKF3's covariance prediction is one of the largest functions in the firmware: about 500 SymPy-expanded statements, 16 KB with the single precision EKF and 22 KB with double. This computes the same F\*P\*F' + G\*Q\*G' from the structure of F in about 2 KB, saving 14.5 KB on F4 boards and 20 KB on H7 boards, for about 0.1% of CPU per EKF lane on an F405.

Supersedes #34740, which loops the regular parts of the expanded code for 7.3 KB and stays bit-exact. Replacing the expansion means the same products are summed in a different order, so results differ by rounding; with the double precision EKF the difference never reaches the logs.

### Classification & Testing

- [ ] Checked by a human programmer
- [x] Automated test(s) verify changes (e.g. unit test, autotest)
- [x] Tested manually, description below (e.g. SITL)
- [x] Tested on hardware

Replay of seven real flights and a SITL Plane log, master against this PR: every EKF3 output and variance (XKF1-4, XKV1-2, all cores) is identical with the double precision EKF. With `--ekf-single` the differences are no larger than master's own single against double, e.g. PD 0.47 mm against 0.59 mm.

A new unit test compares the function with F\*P\*F' + G\*Q\*G' computed densely, F and G by central differences of a separate implementation of `generate_1.py`'s process model, over 2000 random cases covering every stateIndexLim and the quaternion covariance reset.

Whole `CovariancePrediction`, DWT cycle counter with interrupts held off, against master in the same session (bench, so stateIndexLim 15):

| Board | EKF | master | this PR | per prediction |
|---|---|---|---|---|
| SpeedyBeeF405AIO, 168 MHz | single | 26,922 cycles | 29,195 (+8.4%) | +13.5 us, 0.11% CPU at 80 Hz |
| TBS_LUCID_H7, 480 MHz | double | 33,360 cycles | 33,596 (+0.7%) | +0.5 us |

### Description

Only rows 0..9 of F differ from the identity: a quaternion row depends on the quaternion and the delta angle bias states, a velocity row on itself, the quaternion and the delta velocity bias states, a position row on itself and its velocity. `EKF3_predict_covariance()` forms F\*P for those rows, the upper triangle of the 10x10 block of (F\*P)\*F', and G\*Q\*G' from the same coefficients, since G is minus F's bias columns. Everything else is copied. `generate_1.py` now emits F's 49 coefficients instead of the expanded product, and asserts the structure the code relies on, so a model change that breaks it fails at generation.

Detail for reviewers, not needed to review the change in outline:

- The function reads whole rows of P, where the expanded code read only the upper triangle, so it relies on P being exactly symmetric. Every writer of `Pmut` stores both halves (`FinishFusion`, the copy-back, `zeroStatesVarCov`, the bias zeroing in `Control.cpp`); #34740's automated review probed about 136,500 predictions and found no asymmetric element.
- Rows 0..9 of `nextP` hold intermediate F\*P values below the diagonal and in columns up to 15. The caller reads only the upper triangle up to stateIndexLim, and every other user of `KHP` fills it before reading.
- The 10x10 block needs the bias columns whatever stateIndexLim is, so columns up to 15 are read even at stateIndexLim 9 or 12, as master's code did.
- With sympy 1.9, the version the script pins, the old `generate_1.py` reproduces master's 523 statements and the new one the coefficients in this PR. A newer sympy splits the subexpressions differently but gives the same values.
- #34740 also stops copying the rows F leaves unchanged (10 and up) from P to `nextP` and back. That composes with this and could follow on its own.
- The unit test passes with `--ekf-single`, `MATH_CHECK_INDEXES`, ASan and clang; CI runs it in double only. Stack is lower than master: 1,712 B against 2,080 B on CubeOrange.
- SPRacingH7RF's linker script places EKF3 in DTCM by file name, so the new file is added there. That board's copter build does not link on master either with gcc 10.2.1 (`.fastramfunc` overflows ITCM by 140 bytes).
- EKF-related autotests pass, Copter and Plane Replay included; Plane.CompassLearnInFlight is flaky on master too (12 of 30 runs failed against 13 of 30 here).
