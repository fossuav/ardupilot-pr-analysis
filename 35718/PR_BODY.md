### Summary

A Lua script calling `ahrs:get_gyro()` can get a vector torn between two AHRS updates. The generated binding takes the AHRS semaphore, binds the result by reference, gives the semaphore, and only then copies the vector to Lua, so the copy races the thread updating it. The same applies to any enum or userdata result read through a binding with a semaphore. Such a binding now copies the result while the semaphore is held.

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

Testing:
- Generator unit tests: a userdata and an enum result are copied between the semaphore's take and give, for a semaphore, a semaphore pointer and the scheduler's semaphore, and bound by reference where there is none. The copy tests fail on master or if only a plain semaphore copies; the reference test fails if every binding copies.
- 32 bytes on MatekH743 copter.

### Description

The semaphore cannot simply be given after the push instead: pushing allocates Lua memory, which can run the garbage collector or raise a Lua error, so the semaphore would be held through a collection, or never given. A getter that returns by value gains no copy, as the reference only extended its temporary's life, and bindings for objects without a semaphore are unchanged.
