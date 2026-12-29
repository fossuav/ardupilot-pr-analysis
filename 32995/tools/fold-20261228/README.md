# #32995 fold of 2026-12-28

143 commits at `929798d38f` to 111 at `36ac47e780`, same tree, pushed to
`davidbuzz` on 2026-12-28 with Andy's grant. The old head is the local branch
`pre-fold/32995-20261228`. `old_to_new.txt` maps every commit, `fold32995.py`
holds the map and its checks, and `msgs/` the reworded messages.

Evidence: log 63 flew this tree. The silent ESC and PIO UART commits did not
run their new paths in it; Andy decided that DShot and RC on a PIO UART flying
with nothing broken was enough to fold them. The hardware UART option refusal,
NeoPixel, OSD, bootloader, exception reset and Laurel OSD default commits stay
separate, as log 63 does not show the old code for them running.

`sweep.sh` made 96 builds, all OK with no warnings (`results/`). With
consistent builds MatekH743 Copter equals master at #5, 8, 10, 60, 67, 92, 103
and 106, MatekF405 at #103 and 106, and the CubeOrange bootloader at #5 and
106. #107-111 change STM32 output; their trees are those of old #139-143.
