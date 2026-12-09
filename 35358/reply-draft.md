Moved into AP_Math as `sincosf_fast()`, with a unit test that checks the documented error bounds on every float from 1e-4 to pi. It takes `sincosf()`'s arguments, so that a platform with a faster `sincosf()` can be put in its place; renaming it `calculate_sinf_cosf_fast()` is a small change if preferred.

The RP2350 has no trig hardware, and its bootrom has no float library. The candidate for an MCU-specific version was the Pico SDK's hand-written M33 assembler `sincosf()`, but in the notch on an RP2350, run from SRAM, it took 1.5 times as long per call as this C: the rate core was 62.3% busy against 60.8% (67.7% with libm).

Updating every 2nd or 3rd sample would cut the cost in proportion, but it changes how closely the notches track the motors, so it would be a behaviour change of its own.
