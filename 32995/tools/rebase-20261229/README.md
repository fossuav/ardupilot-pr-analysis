# #32995 rebased, 2026-12-29

111 commits at `36ac47e780`, on master `8463fe86f8`, to 107 at `07b21b6bc6`,
on `c48f309951`, pushed to `davidbuzz` in two steps with Andy's grants.

1. `e2e161c7eb`, 108 commits: #35852, #35854 and #35855 had merged, so their
   commits went. The other 108 kept their patches, messages, authors and
   dates.
2. `07b21b6bc6`, 107 commits: `07e780f547`, "make UART thread start-up safe
   to race", dropped ([bench-2026-12-29.md](../../bench-2026-12-29.md)). Its
   tree is that of the bench build `9312be5f`.

`new.lst` lists step 1's commits and `stm.lst` the STM32 points built.
`results/` has step 1's builds, all with no warnings. #1-106 leave STM32
output unchanged. With consistent builds MatekH743 Copter equals master at
#5, 8, 10, 60, 67, 92, 103 and 106, MatekF405 at #103 and 106, and the
CubeOrange bootloader at #5 and 106.

For step 2 RPI_UAVFC Copter, Plane and Rover, Laurel, Pico2 and MatekF405
built with no warnings. MatekF405 Copter is 868376 B against master's 868360.
