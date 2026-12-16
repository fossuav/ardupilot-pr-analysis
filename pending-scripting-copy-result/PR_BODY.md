### Summary

A generated Lua binding for an object with a semaphore read an enum or userdata result through a reference after giving the semaphore, so where the getter returns a reference to state the semaphore guards, as `AP_AHRS::get_gyro()` does, the copy pushed to Lua raced the thread updating it. The binding now copies the result while the semaphore is held.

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
