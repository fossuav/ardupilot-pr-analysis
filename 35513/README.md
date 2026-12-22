# PR 35513: AP_Scripting: run Lua scripts from their compiled code in flash

https://github.com/ArduPilot/ardupilot/pull/35513, opened 2026-12-02 from
andyp1per `lua-flash-store`, base upstream master `ed68f4e6aa`, head
`aa86ffa6a6` at opening, `1fa845dd2e` from 2026-12-03 with the cache
rework folded in (old head kept as local branch `lua-flash-store-r4`),
15 commits; made a draft on 2026-12-03 to keep discussion
down while the change is this large. Recorded as `lua-flash-store/` until
the PR existed. The 44 commits before the squash, which most hashes below name,
are on the local branch `lua-flash-store-r2`, whose tree is the PR's
without round three's fixes; `lua-flash-store-r3` holds the series with
those fixes as fixup commits, its tree the PR's own.
Goal set 2026-12-02: run a 200 KB Lua program within the RAM an RP2350 has
for scripting, generic to any board. On 2026-12-04 the RAM cache came out
of the PR, with its plumbing commit `a1ac438582`, after the RP2350 bench
below ("RP2350 bench", Decision). Head `564cb23d39` from 2026-12-04, 18
commits: the 13 left after that, two that cut the image build's heap
(`e4dc3a6fa8`, `51d9533ca1`) and three that keep AP_Param's parameter
count as a script adds parameters (`900c3e7bf7`, `7b1d82ac59`, test
`564cb23d39`).

**2026-12-12, restacked:** force-pushed as `9661e576e5`, 21 commits on
master `5e0714da7e`, from `672da4aa98`, 19 commits on `ed68f4e6aa` (kept
as local branch `lua-flash-store-r5-pre`). The first seven are the PRs
split out of this one, at their current heads and kept until each merges:
#35553 (three commits at `1e99891943`: the failed read, `feof()` and
`clearerr()`, and `errno`), #35554 (`f0c532307b`) and #35552 (three at
`21b8acf599`). This PR's own change starts at commit 8. The UTF-8 autotest
fix moved beside the image test, its only user: nothing on master writes
non-ASCII through `install_script_content()`. Andy chose to keep the
spare-flash commits (the AP_HAL API, SITL emulation, `SPARE_FLASH_KB`,
the ChibiOS pages and the bootloader's ECC check) in this PR rather than
split them into one of their own.

**2026-12-15, rebased:** #35552 (`cf94f647aa`), #35553 (`279c4318f6`)
and #35554 (`d6813a3081`) merged overnight at the heads this PR carried,
so the rebase onto master `b8362e4470` dropped its first seven commits as
already applied and replayed its own 14 unchanged (range-diff all `=`).
Force-pushed as `518c2c82c6`; the old head is kept as local branch
`pre-rebase/lua-flash-store-20261215`. With images off, CubeOrange and
MatekF405 Copter `.bin` are byte-identical to master `b8362e4470`
(`--consistent-builds`, `../32995/tools/commit_sweep.py` base against
tip), and SITL Copter builds, with no warnings. The description lost the
paragraphs on the seven commits and on #35552's recount, and now says
byte-identical to master.

Andy's requirement for the restack: with `AP_SCRIPTING_LUA_IMAGE_ENABLED`
off, this PR's own commits change no compiler output. Each of the 14 was
built with `--consistent-builds` by `../32995/tools/commit_sweep.py`, then
base against tip again on the final stack:

| Target | Result |
|---|---|
| CubeOrange, MatekF405 and PixFlamingo Copter `.bin` | identical at every commit |
| CubeOrange bootloader | identical at every commit |
| MatekL431-Periph `AP_Periph.bin` | identical but for the 4-byte `git_hash` in its app descriptor |
| SITL Copter | stripped binary identical; `.symtab` differs by the renamed static |

Two changes made it so. The SITL commit swapped `Empty::Flash` for the
emulated flash unconditionally; the HAL now gets `HALSITL::FlashDriver`,
which is `Empty::Flash` without images. And `HAL_SITL_Class.cpp` keeps its
line count, as the `assert()` in `HAL_SITL::run()` compiles its line number
into SITL: the include it gains replaces one of two blank lines.

Cold reads of the SITL emulation found, and this push fixed: `-w`'s help
text names the spare flash (behind the guard); a failed unlink in
`wipe()` is reported; a new `spare_flash.bin` is created with `O_EXCL`
and deleted if its erase fails, so the next start retries; an existing
one must be a regular file of 1 MiB or is reported ("delete it to start
again") and left alone, where before it was erased if its size differed.
A first version took size 0 to mean new, and would have written to an
existing empty file or a device; the second cold read caught it. Checked
in SITL with images on: a 100-byte and an empty file are refused and left
as they were, `-w` gives a new erased file, and `ScriptingLuaImage`
passes from a 290 KB image.

**2026-12-22, flown again:** `alpha3-auto-acro` `a86e4919d7` carries the
head `518c2c82c6`, all 14 commits patch-identical, with the RP2350 hwdef
commit that turns images on. Log 52 of 2026-12-22 (`STAT_BOOTCNT` 54, on
Raspberry Pi's R4 in the RP2350 quad) loaded AutoAcro and flew its display
to move 7, the applet ticking at 92 Hz (`GUIA` median 10.9 ms, p90 19.5),
core 0 at 63% in flight, free memory 39.2 KB beside the 100 KB scripting
heap. With `SCR_DEBUG_OPTS` 8 the log does not record the image message,
so it does not itself show the script ran from the image.

**2026-12-08 and 2026-12-11, flown:** the RP2350 Copter quad has run
AutoAcro (`autoacro.lua`, its CRSF menu and modules) from an image in
flight, on alpha2 and alpha3 builds carrying this PR as alpha2 took it on
2026-12-08 (alpha3 `8aa8e696df` to `79dcc77773`, with the RP2350 hwdef
commit `aeba9cb4b7` that turns images on), #35552's count fix included.

- 2026-12-08, log 25 (`STAT_BOOTCNT` 86), Loiter only: `autoacro.lua`
  at 20 runs a second, 0.41 ms median, heap 57.4-58.0 KB with no growth
  (`../32995/bench-2026-12-08.md`, section 5).
- 2026-12-11, logs 29-32 (`STAT_BOOTCNT` 98, 99, 102, 103), "Lua: image
  of 18/18 files, 409 KB": a float loop alone, then two displays to
  their ninth and tenth moves. The applet asks for a 10 ms tick in a
  figure and got 92-93 Hz (median 10.7-10.9 ms, p90 19-20 ms, one `GUIA`
  record per call), where the Marmotts' H743 running it from the heap
  gives 24.5 Hz. Core 0 ran at 34% over the displays, with no long
  loops and no log data dropped. The first run at boot took 3.3-4.2 s.

So the bench's estimate of 6-13 ms of core 0 a flying tick (ap_lua's
AutoAcro journal, 2026-12-04) was pessimistic. Detail in the RP2350
repository's `Tools/RP2350/HISTORY.md`, 2026-12-11.

## What and why

A script's compiled code - functions, constants, strings - is most of what
it holds in the scripting heap, about 1 KB of heap per KB of source, and
compiling a file peaks at 1.5-1.7 times that. With
`AP_SCRIPTING_LUA_IMAGE_ENABLED` (off by default everywhere), scripting
start compiles every script and module into an image in spare flash and
runs them from it:

- The image holds compiled functions, constants and strings at the address
  they are read from. Its objects are permanently black, so the collector
  never marks or frees them, and its short strings are interned first, so a
  string has one object whether made at run time or read from flash
  (`lua/src/limage.c`).
- The compiler hands each function to the image as it closes it and the
  scanner table is emptied as it grows, so building needs the heap for a
  file's strings and its open functions, not the whole file
  (`lua/src/lparser.c` trimscanner). Since 2026-12-04 the table is
  emptied at 256 nodes, not 512 (`51d9533ca1`), and the build collects
  its garbage after each function goes in (`e4dc3a6fa8`); see "Fixes
  measured" below.
- The image is rebuilt only when a script, the firmware or (if a file ran
  out of memory) a larger heap calls for it, only while disarmed, and is
  reused across reboots. Scripts that do not fit compile into the heap as
  before (`lua_image.cpp`).
- `hal.flash->get_spare_pages()` gives the pages: a board's `SPARE_FLASH_KB`
  reservation, or, on STM32s other than the H7, the whole pages after the
  firmware where crash dumps are not kept in flash. An H7 needs the
  reservation, and a bootloader built from the same hwdef, which checks it
  for ECC errors apart from the firmware (`afdd663dfd`). SITL emulates the
  pages in `spare_flash.bin`.
- An optional RAM cache (`AP_SCRIPTING_LUA_IMAGE_CACHE_BYTES`, default 0)
  keeps copies of the busiest functions, for flash that is slow to execute
  from (RP2350 XIP). Taken out of the PR on 2026-12-04; see "RP2350
  bench" below.
- Added 2026-12-04, apart from images: `add_param()` no longer throws
  away AP_Param's cached parameter count. It adjusts a current count by
  one for a hidden parameter made visible, and leaves a stale one to the
  recount already due (`7b1d82ac59`). Before, the IO thread recounted
  every parameter after each one a script added, 364 ms a recount on an
  RP2350 at a higher priority than scripting, so a script adding 52 took
  20 s to load (from the commit message; measured below, 19.86 s ->
  0.93 s).

## Measured

All tier 2 (64-bit SITL, autotest harness `LuaHeapNeeded` or its
predecessor) unless marked host. The 200 KB program is
`Tools/scripts/lua_large_program.py --size-kb 200`: 22 applets wrapped as
functions, 209 KB of source. A 32-bit board needs less than the 64-bit
figures; the host estimate of its image is 222 KB.

| Head | Build | Program | Smallest SCR_HEAP_SIZE | Held after load |
|---|---|---|---|---|
| `ed68f4e6aa` (master) | default | 1 file | 480 KB | 299 KB |
| `ed68f4e6aa` (master) | default | 6 modules | 323 KB | 301 KB |
| `41c8c6daf9` | image in RAM | 6 modules | 110 KB (142 KB for all 7 in the image) | 13 KB |
| `c0508d4f12` | image in flash, streaming | 1 file, image rebuilt each try | 75 KB | 12 KB |
| `c0508d4f12` | image in flash, streaming | 1 file, image already built | 19 KB | 12 KB |
| `ae49c2f361` | image, 8 KB cache | 1 file, image already built | 16 KB or less (the search's floor; the cache pool did not fit, so no cache) | 12 KB |
| `ae49c2f361` | image, 8 KB cache | 1 file, image rebuilt each try | 75 KB | 22 KB (pool included) |
| `ae49c2f361` | image, 8 KB cache | 1000 KB in 10 modules against 1 MB of emulated flash | partial image: 10 of 11 files, the last compiled in the heap | 191 KB |
| `0ce1778570` | image, 8 KB cache | 1 file, image rebuilt each try | 75 KB | 22 KB (pool included) |
| `0ce1778570` | image, 8 KB cache | 1 file, image already built | 16 KB or less (the floor) | 12 KB |

Hardware, 2026-12-02, tier 1: TBS Lucid H7 (STM32H743), Rover at
`b00b38d1b2` with `SPARE_FLASH_KB 128`, the board's original bootloader,
no SD card. The program (`lua_large_program.py --size-kb 60`, 79 KB in one
file) was embedded with `ROMFS/scripts/`, and `SCR_DEBUG_OPTS` 66 kept the
heap fixed and reported its use.

| Firmware | Smallest SCR_HEAP_SIZE | Held after load |
|---|---|---|
| images off | 174-180 KB (bisected) | 97,857 B |
| images on, image already built | 16 KB or less (not searched lower) | 7,176 B |
| images on, building the image | 72-80 KB (stepped up 8 KB a boot) | - |

The image is 94 KB (host estimate 98 KB) and built, first erase included,
within 1.7 s of "ArduPilot Ready". The image code costs 7,184 B of this
Rover build. Below 80 KB the build ran out of memory part way through
the file and kept the heap as its note, so each larger heap retried it at
the next boot, as designed. SITL's scripting heap is the system malloc
with a byte count and never fragments; ChibiOS's is one fixed region, so
SITL heap figures are a lower bound for a board, with images or without.
With 128 KB reserved, Lucid H7 Rover has 110 KB of flash left with the
program embedded, plane 3 KB, and copter does not fit.

2026-12-04: the 72-80 KB build figure above is from `b00b38d1b2`, before
the two build-heap fixes. On the same board (Copter, the program on the
SD card, `heap_needed.py`) the build needs 76 KB without them and 45 KB
with them; see "The same on the H7" under "RP2350 bench" below.

Speed, 2026-12-03, tier 1: the same Lucid H7, Rover built with
`--enable-stats` three ways from `aa86ffa6a6` - images off, images on,
images on with an 8 KB cache - each embedding `img_bench.lua` from
`tools/cases/make_img_bench.py`. SCR_HEAP_SIZE 200 KB, SCR_VM_I_COUNT
1000000, SCR_DEBUG_OPTS 64. Each entry is the fastest of 7 batches of 20
calls, less an empty closure, in us per call; the table gives the median
over 3 passes of 4 consecutive runs (12 values each). The images-on boot
confirmed it ran from an 87 KB image (host estimate 94 KB).

| Entry | Heap | Image | Image + cache | Image | Cache |
|---|---|---|---|---|---|
| arith loop x100 | 86.8 | 86.8 | 93.9 | -0.1% | +8.2% |
| lua calls x100 (500 calls) | 636.5 | 629.7 | 988.7 | -1.1% | +55.3% |
| table keys x100 | 154.4 | 153.5 | 159.9 | -0.6% | +3.5% |
| big function (17 KB of code, over the 16 KB D-cache) | 851.3 | 846.9 | 930.3 | -0.5% | +9.3% |
| 200 functions (over the 64 slots) | 421.2 | 431.2 | 675.0 | +2.4% | +60.2% |

Running from the image costs nothing measurable on an H7, even for code
larger than the data cache. The cache, with temporary counters (not in
the PR) reporting every 5 s, worked as designed - 13 copies made, 6
dropped, 5 moved, at most 7 resident in 352 B of the 8 KB - but made
every entry slower, the big function too, which is never copied. So its
cost is not in running copies: every call and return goes through slot
lookups (about 0.7 us a call on the call-heavy entries), and straight-line
code is 4-9% slower as well, which suggests the accessor calls change how
the VM loop is compiled (a hypothesis, not measured). On an H7 there is
nothing for the cache to win. The 200 equally busy functions, about three
to a slot, cancel each other's net counts, so none was copied.

Cache rework, 2026-12-03 (local commit `5becfd3ea7` on lua-flash-store, not yet pushed): one
lookup a call that sets both code and constants, the constants kept in
the frame for the return, and one elected challenger per slot. Same
board and benchmark. "Cache off" and "cache on" are one firmware, the
cache kept from starting by a test-only switch (SCR_USER6, in the
uncommitted counter patch), so their difference is the cache's own
work, free of layout changes between firmwares.

| Entry | Image (rework) | Cache off | Cache on | On vs off | On vs image |
|---|---|---|---|---|---|
| arith loop x100 | 87.0 | 91.3 | 91.5 | +0.2% | +5.1% |
| lua calls x100 | 626.5 | 652.2 | 746.0 | +14.4% | +19.1% |
| table keys x100 | 153.2 | 156.8 | 157.8 | +0.6% | +3.0% |
| big function | 871.7 | 905.3 | 906.0 | +0.1% | +3.9% |
| 200 functions | 430.9 | 475.6 | 572.9 | +20.5% | +33.0% |

The active cache's cost is now per call only: about 0.19 us a call for a
slot's function (55% before the rework, 14% now on the call-heavy entry)
and about 0.5 us for functions contending a slot. Copies: 33 made, 1,200
B, against 7 before, so equally busy functions now keep slots. Building
the cache in, unused, costs 3-5% on straight-line code against the image
build; as the active cache adds nothing there, that looks like code
layout, not the cache's work (not proven).

A Codex cold read of the rework found: an owner unseated by one call of
another in the next callback, as the contest compared only the last run;
a function too large to copy taking a slot from one that fits; the
table-size comment 512 B low (now about 1.8 KB on 32-bit). Fixed before
folding: a challenger must beat the owner's averaged score, and a
function too large to copy gives its slot up. Left as a note: with a
light owner and two near-equal busy challengers interleaving in one slot,
their votes cancel and the light owner keeps it; no worse than no cache,
and a better rule is new mechanism before the RP2350 shows the cache is
worth keeping. Host stress case over 300 runs: 394 copies, 285
evictions, 615 handovers (1,139 handovers before). Per-call cost
unchanged (the fixes run only at updates); not re-measured on hardware.

Host measurements (tools below, 64-bit host, Lua sizes computed for a
32-bit board where stated):

- Across the 51 applets, compiled code is 1.0 KB per KB of source (0.6 to
  1.7) on a 32-bit board: bytecode 20%, line tables 20%, string constants
  21%, constant arrays 12%, debug names 19%, function headers 7%. Moving
  only bytecode and line tables to flash, the first idea, saves 40% and
  does not reach the goal.
- Compile peak over held: 1.5 to 1.7.
- Build peak for the 200 KB file: 503 KB compiling whole, 179 KB with
  streaming and the table trim, 118-141 KB with the build's GC pause at
  100 (`BUILD_GC_PAUSE`); 118 KB before and after round 2's trim fix.
- Round 2's trim cases (`cases/make_trim_cases.py`), build peak before and
  after `d122888508`: two functions of 400 long strings 146 -> 127 KB, 280
  ended long locals 133 -> 117 KB, 1500 pending gotos 406 -> 406 KB.
- The cache: under gdb, after the first update 594 of 601 calls in an
  image state started in RAM copies.
- Identical output, plain against image, with Lua's asserts, API checks,
  ASan and UBSan: `cases/*.lua`, the 200 KB program, a partial image, and a
  line hook's line-number sum while functions run from RAM copies.

Flash, CubeOrange copter at `4f0e814ff9`: +5,020 B with images (no cache).
With images on at `ad5f1b14eb`: CubeOrange copter with `SPARE_FLASH_KB
256` (sectors 14-15) ends 44 KB short of it; MatekH743 copter with
`SPARE_FLASH_KB 128` (sector 13) is 704 B too large, plane fits with
9 KB to spare. Without a reservation an H7 now has no spare pages.

## RP2350 bench (2026-12-04)

Written on 2026-12-04 apart from the record above, and joined to it the
same day when the two histories were rebased together. Conclusions,
Decision and Benchmark results were taken on `1fa845dd2e`'s 15 commits,
cache included (see Builds); the other subsections name their own heads.
It records the RP2350 measurements the PR description left open
("the RP2350, where it is still to be measured"). All are bench measurements
on hardware (no flight), taken 2026-12-04.

### Back to back on the RP2350 (2026-12-04, PR head 564cb23d39)

The RP2350 branch (#32995) at `beb7d760b8` against the same commit with the
PR's 18 commits on top (`b564c49a73`, the PR at `564cb23d39`; 17 identical
by `git range-diff`, one with a resolved context line), images on. Both on
one RPI_UAVFC Copter, flashed one after the other, with the same parameters
(`SCR_HEAP_SIZE 122880`, `SCR_VM_I_COUNT 1000000`) and nothing else in
`/APM/scripts`. No bench-only code in either build.

| | before | after |
|---|---|---|
| firmware | 1,420,556 B | 1,427,744 B (+7,188) |
| 79 KB program: heap to load | does not load (120, 132 KB run out; 140 KB cannot be allocated) | 12 KB (fails at 8) |
| its heap once loaded | - | 7,176 B |
| heap to build its image, once per change | - | 46 KB (fails at 43) |
| its first run | - | 1.7-3.0 ms |
| script adding 52 parameters as it loads | 19.86 s | 0.93 s |
| VM benchmark: heap held | 93,751 B | 19,352 B |
| arith (median of 5 restarts' best) | 7,199 us | 7,118 us (-1.1%) |
| calls | 8,614 us | 8,573 us (-0.5%) |
| table | 10,466 us | 10,382 us (-0.8%) |
| bigfn (one 14 KB function) | 1,922 us | 2,614 us (+36%) |
| fns200 (200 small functions) | 6,517 us | 11,755 us (+80%) |

- The 79 KB program is `lua_large_program.py --size-kb 70` (79,473 bytes,
  built from applets). Its 37 `add_param` calls are inside functions its
  load does not call, so its first run does not show the parameter fix;
  `params52.lua` does: `add_table` and 52 `add_param` at load, timed in
  the script. Before, each add made the IO thread recount every parameter
  (364 ms on this board, at a higher priority than scripting); after, one
  recount for `add_table`, then about 10 ms an add.
- The speed rows match the earlier runs below (arith +1%, calls +2%, table
  -1%, bigfn +35%, fns200 +84%): code that fits the 16 KB XIP cache runs
  at heap speed from the image, code that does not pays for it.
- Raw output: `results/b2b/` (`vm_before.txt`, `vm_after.txt`,
  `lp70_after_load.txt`, `lp70_after_build.txt`, `other.txt`); script
  `tools/rp2350_bench/params52.lua`.
- The board was put back on `72047fff` with its parameters (checked
  against a backup) and `LED_roll.lua`, `SCR_ENABLE 0`.

### Conclusions

1. **Memory: the PR does what it says on the RP2350.** A 79 KB program
   (`lua_large_program.py --size-kb 70`, 79,473 bytes, the size of the
   PR's H7 figure) does not load from the heap at any size the board can
   allocate (fails at 120, 132 and 140 KB, against ~150 KB free with
   scripting off). From the image it loads in a 16 KB heap (the smallest
   tried) and holds 7.2 KB. Building its 93 KB image needed a 77 KB heap
   (fails at 74) as first pushed, 45 KB with the two fixes below, on the
   H7 as well. The benchmark program below holds 89.8 KB of heap when
   compiled into it and 15.3 KB when run from its image.
2. **Speed: running from the image costs nothing for tight loops and up to
   1.84x for code that does not fit the XIP cache.** The Lua interpreter
   itself runs from XIP flash on both builds; what changes is whether the
   bytecode, constants and Proto headers come through the same 16 KB XIP
   cache.
3. **The RAM cache (`AP_SCRIPTING_LUA_IMAGE_CACHE_BYTES=16384`) is a net
   loss on the RP2350 as written.** Every Lua call pays about 1.1 us for
   the slot lookup (calls +28%), workloads with no calls in the timed loop
   are 4-9% slower, and it wins only where one large function dominates
   (14 KB function alone: image +28%, cache +5% over the heap). Two
   findings for the PR:
   - The slot hash `(address >> 3) & 63` clusters: the benchmark's 200
     same-sized functions sit in the image at a fixed stride and took
     14 of the 64 slots (7 copies, 344 bytes). A Fibonacci hash
     (`(addr * 0x9E3779B1) >> 26`) fills all 64 slots (59 copies), which
     takes fns200 from +96% back to +83%, level with the image without a
     cache, but no better.
   - A copy moves code and constants, not the Proto header that every call
     reads (`numparams`, `maxstacksize`, `is_vararg`), so a small function
     still misses in flash on every call even when copied.
4. **Running from the image does not measurably load the flight code.**
   With the benchmark looping (lowest priority, core0), XIP misses are
   1.32 M/s from the image against 1.11 M/s from the heap (0.82-0.90 M/s
   with scripting stopped); main loop load is 24.1% against 24.2%. Core1's
   rate thread was not measured directly.
5. **Building an image parks core1 for about a second.** Every erase and
   page program parks core1 (rate thread, IMU bus, rcout) in SRAM. Over the
   1.8 s build of the 93 KB image, core1 was parked for ~1.0 s in 234 parks:
   23 long ones (the image spans 24 4 KB sectors, so these are the erases)
   of median 33 ms, at most 39 ms each, and 211 short ones, the page
   programs, of about 1 ms. The build runs only disarmed, as the PR says, but
   on an RP2350 that is a stall of both the rate loop and IMU sampling, not
   only of the scripting thread.

### Decision

2026-12-04, Andy: the RAM cache (`6e2ce82e6e`) comes out of the PR, and with
it `a1ac438582`, which only routed a function's code and constants through
macros so the cache could substitute them. The measurements above are left
as taken.

### Build heap profile (2026-12-04, after the cache came out)

Building the image of the 79 KB program needs a 77 KB heap on the RP2350
and 67 KB in SITL, though it runs in 16 KB. A bench-only profiler
(`a41ec4b406` on branch `lua-image-buildprof`, `d5446a8a9a` on
`rp2350-lua-buildprof`) writes `lbp.csv` at every function handed to the
image: heap in use, the highest point and largest single allocation since
the last line, and what the live objects hold. It takes a full collection
first (always on the board, with `LBP_FULLGC` in SITL), so each line is
the live set.

| | SITL (64-bit) | RP2350 |
|---|---|---|
| Heap the build needs, as the PR stands | 67 KB | 77 KB (fails at 74) |
| Same, with a full collection at each hand-off | 67 KB | 50 KB (fails at 47) |
| Lua's own peak, full collection at each hand-off | 65.8 KB | 41.9 KB |
| Largest live set at a hand-off | 49.2 KB | 31.5 KB |
| Largest single allocation at the peak | 16,384 B | 10,240 B |

- The peak is the live set plus the compiler's scanner/constant table
  (`ls->h`) growing from 256 to 512 nodes: every jump of more than ~10 KB
  comes with that one allocation (512 nodes x 32 B in SITL, x 20 B on the
  board), and the table is 1-2 KB again after the next trim. `trimscanner()`
  only empties it once it has reached `LUA_IMAGE_TRIM_NODES` (512), so it
  always grows to that first, holding the old array during the rehash.
- On the board 27 KB of the 77 is garbage left between collections. In
  SITL it costs nothing, as the emergency collection on a failed allocation
  reclaims it and the byte-counted heap never fragments; on the board that
  collection leaves holes, and the 10 KB node array needs a contiguous
  block. A full collection per hand-off made no difference in SITL (67 KB
  with and without), which was first read as "no garbage"; the board shows
  otherwise. Its cost in build time was not measured.
- The rest of the 50 KB is ~8 KB of allocator overhead over Lua's 41.9 KB.
- Live set on the board at its largest (report 70, line 2306): open
  functions 10.3 KB (mostly the open applet: 322 constants, 4 KB of
  constant array at capacity 512), strings 7.9 KB, the scanner table
  5.2 KB, the builder's userdata 4.3 KB (1024 string buckets of 4 B, sized
  from the source at 128 B a bucket), global string table 1 KB.
- Raw lines: `results/build_heap/` (`rp2350_fullgc.csv`, `sitl_fullgc.csv`,
  `rp2350_heap_needed_fullgc.txt`); `tools/rp2350_bench/lbp_summary.py`
  summarises one.

#### Fixes measured (2026-12-04)

Both went onto the PR branch as `e4dc3a6fa8` (a full collection after each
function is written to the image, after the scanner trim) and `51d9533ca1`
(`LUA_IMAGE_TRIM_NODES` 512 -> 256). Measured on the RP2350 with
`variant.sh` (3 timed builds at 120 KB, then `heap_needed.py ... rebuild`),
the 79 KB program, branch `rp2350-lua-gc` with a bench-only build timer:

| | heap to build (fails at) | build time, median of 3 |
|---|---|---|
| V0 as pushed (`609c1a19b7`) | 76 KB (73) | 2059 ms |
| V1 + collect after each function | 48 KB (45) | 2079 ms |
| V2 + trim at 256 nodes (now the PR) | 45 KB (42) | 2079 ms |
| V3 + trim at 128 nodes | 45 KB (42) | 2094 ms |

- With V2 a 209 KB program (`--size-kb 200`) builds its 222 KB image in an
  83 KB heap (fails at 80), in 5.1 s. V0 could not be compared: at 140 KB
  the scripting heap starves the rest of the board (MAVFTP and the
  scripts directory fail), so that run is void.
- The collections cost 29-39 ms of the 79 KB program's 2.1 s build (77 of
  them) and 90-95 ms of the 209 KB program's 5.1 s (204): ~0.46 ms each,
  flat, as the live set does not grow with the file.
- With the trim at 256 the image is 94 KB, not 93; at 128 the failing
  build stops at 65 KB of image, where the open 322-constant applet is,
  so the peak is now the function being compiled.
- Raw output: `results/build_heap/rp2350_fix_variants.txt`,
  `rp2350_gc_time.txt`.

#### The same on the H7 (2026-12-04)

TBS_LUCID_H7 (COM29, bootloader COM27), Copter, the same 79 KB program on
the SD card, `heap_needed.py ... rebuild` from 30/130 KB. `SPARE_FLASH_KB
128` came from `--extra-hwdef`, not the tree: with storage in sectors
14-15 it leaves the firmware 1536 KB, and Copter with images on overran
that by 6 KB, so ZigZag, SystemID and FlowHold were compiled out (Copter
keeps the board's parameters; Rover would have wiped them).

| | heap to build (fails at) | build time |
|---|---|---|
| before the fixes (`609c1a19b7` + timer) | 76 KB (73) | 756-762 ms |
| PR head (`51d9533ca1` + timer) | 45 KB (42) | 754-773 ms |

- Same as the RP2350 to the KB, and the old setup's 72-80 KB (Rover, the
  script in ROMFS) matches the 76 KB before the fixes, so the method
  agrees with the original figure. The collections cost no build time
  that shows on the H7.
- The image also holds `scripts/modules`: with the board's
  `crsf_helper.lua` left in, the image was 2 files, 106 KB, and the heap
  figure still 45 KB.
- Some tries took ~8.5 s from the restart command to the image message,
  others ~3 s, on both builds and at any heap; the timer puts the build at
  0.76 s every time, so the wait is outside the build.
- Raw output: `results/build_heap/h7_heap_needed.txt`. The board was put
  back on `e87d40e0f3` master (as found), its scripts restored and its
  1284 parameters checked against the backup.

### Benchmark results

`bench_vm.lua` from `tools/rp2350_bench/make_bench.py` (defaults): the five
workloads of the PR's H7 measurement, every one timed once per run so the
cache sees every function called every run; 30 warm-up runs, then the min
and median of 60. Each cell is the median over scripting restarts (n) of
each restart's min batch time, and its change against the heap.

| workload | heap | image | image + 16 KB cache | cache + Fibonacci hash |
|---|---|---|---|---|
| arith (12,000 instr) | 7076 us | 7128 us +1% | 7693 us +9% | 7553 us +7% |
| calls (2000 calls) | 8172 us | 8361 us +2% | 10495 us +28% | 10594 us +30% |
| table | 10400 us | 10347 us -1% | 10876 us +5% | 10806 us +4% |
| bigfn (14 KB, 1 call) | 1923 us | 2600 us +35% | 2716 us +41% | 2752 us +43% |
| fns200 (800 calls) | 6307 us | 11621 us +84% | 12342 us +96% | 11572 us +83% |
| bigfn alone, 4 calls | 9865 us | 12665 us +28% | 10360 us +5% | - |
| 48 small functions | 1321 us | 1657 us +25% | 1817 us +38% | - |

n = 5 for the full benchmark, 3 for the two variants. Restart-to-restart
spread of the mins is within about 2%. The arith and table changes on the
cache builds come with no calls in the timed loop, so they are the cost of
the cache build's VM (frame-held constants, code layout), not of lookups.

The cache's behaviour was read from a bench-only diagnostic (slots owned,
copies, bytes used, top score each run, with `SCR_DEBUG_OPTS` 2):

- full benchmark, PR hash: 14 slots owned, 7 copies, 344 bytes
- full benchmark, Fibonacci hash: 64 slots owned, 59 copies, 3256 bytes
- 14 KB function alone: copied (14,384 bytes) after 5 runs, when its score
  reached 16; run time fell from ~15.5 ms to ~11.5 ms

### Caveats

- **bigfn is 14 KB, not the H7's 17 KB.** 15.5 KB does not compile in a
  120 KB heap on the images-off build (past 4096 instructions the parser
  doubles its code and line-info buffers to 32 KB each), so the heap column
  could not be measured at 17 KB. It is still close to the 16 KB XIP cache,
  which the firmware shares.
- The single-call bigfn min (1.9 ms on the heap) is lower than the 4-call
  variant's per call (2.47 ms): a one-call batch is more often missed by
  preemption. Compare within a row, not across rows.
- Heap figures use `SCR_HEAP_SIZE` 120 KB on every build, so the benchmark
  loads from the heap; the board default is 50 KB.
- Core1's rate thread timing was not measured under the image workload,
  only main loop load and the XIP counters for both cores together.
- The bench has no GPS fix or compass calibration and resets EKF3 every
  ~12 s regardless of firmware (see the bench notes); nothing here depends
  on it.

### Builds

All from branch `rp2350-lua-image-bench` in the worktree
`~/github/rp2350-lua-image`: the RP2350 branch at beb7d760b8 with the PR's
15 commits cherry-picked (one trivial conflict, `AP_Scripting_config.h`),
board RPI_UAVFC, Copter.

| build | commit | waf defines | flash |
|---|---|---|---|
| images off (heap) | 72047fff0b | - | 1,420,388 |
| images on | 72047fff0b | `AP_SCRIPTING_LUA_IMAGE_ENABLED=1` | 1,427,508 (+7,120) |
| images on + cache | 72047fff0b | `+ AP_SCRIPTING_LUA_IMAGE_CACHE_BYTES=16384` | 1,428,592 |
| cache + diagnostic | 73f2650040 (bench only) | as above | - |
| cache + hash | ad427cf6f6 (bench experiment) | as above | - |

73f2650040 and ad427cf6f6 are bench-only commits, not for the PR. The
"image + 16 KB cache" column, variants included, ran on 72047fff0b itself;
the slot counts came from 73f2650040, which adds only the diagnostic
message, and the hash column from ad427cf6f6, which has both.

### Files

- `tools/rp2350_bench/make_bench.py` - writes `bench_vm.lua` and its
  variants (`--workloads`, `--bigfn-n`, `--nfns`, `--runs`); the default
  output is the file measured above.
- `tools/rp2350_bench/run_bench.py` - N scripting restarts, every
  STATUSTEXT to a results file.
- `tools/rp2350_bench/heap_needed.py` - bisects the smallest
  `SCR_HEAP_SIZE` a program loads in, optionally rebuilding the image each
  try.
- `tools/rp2350_bench/park.py` - samples core1's PCSR through OpenOCD and
  counts samples in `c1_xip_lockout_handler`.
- `tools/rp2350_bench/load.py`, `xipctr.py` - main loop load and XIP
  counters.
- `tools/rp2350_bench/oocd_release.py` - releases OpenOCD safely before a
  reboot; `stop_bridge.sh` frees COM15 for an upload.
- `tools/rp2350_bench/bridge.py`, `mav.py`, `param_dump.py` - bench access
  (see the bench notes in the 32995 tools).
- `results/` - raw outputs: `heap_off_build.txt`, `image_on_build.txt`,
  `image_cache16_build.txt`, `image_cache16_hash_build.txt`,
  `heap_needed.txt`, `xip_load.txt`, `park_core1_image_build*.txt`,
  `board_bench_vm.txt` (the board's own result file).

### Reproduction

Bridge COM15 to 127.0.0.1:5770 with Windows Python (`bridge.py`), set
`SCR_ENABLE 1`, `SCR_HEAP_SIZE 122880`, `SCR_VM_I_COUNT 1000000`, put
`bench_vm.lua` in `/APM/scripts`, and run `run_bench.py OUT 5 LABEL` on
each build. For the image builds, change the file once (a trailing comment)
with `SCR_DEBUG_OPTS 2` set to see the build and "running from" messages.
Stop OpenOCD with `oocd_release.py` before any upload or reboot.

## Measured and rejected

| Change | Argument for it | Why not |
|---|---|---|
| Bytecode and line tables only in flash | Small VM change: only `p->code` moves | 40% of compiled code; a 200 KB file still holds about 120 KB and compiles at 1.7 times that (host) |
| Image in a RAM region outside the scripting heap (`41c8c6daf9`) | Works on any board without flash support | Moves code, saves no RAM; removed at `c0508d4f12` |
| Heap size in the image's identity (`b84cf95817`) | Retries files that ran out of memory when the heap grows | Rebuilt the image, erasing flash, on every SCR_HEAP_SIZE change, and made "run from an image" unmeasurable; replaced by a heap note in the header (`660cc934ce`) |
| SCR_DEBUG_OPTS bit 7 to bypass the image | One firmware for with/without comparisons | AP_UInt8 goes over MAVLink as INT8, so a GCS cannot set 128 or above |
| Trim without re-anchoring long names (`7498b7ac62`) | Frees the scanner table's strings once their functions are in flash | Locals and upvalues longer than 40 bytes compiled as globals after a trim (review repro, `cases/long_names.lua`); fixed `d57ecb63ab` |
| Cache: last caller takes a slot, idle counted per run (`58cfeaa1bd`) | Simple | A rarely called function could lock the hottest out; a 1 Hz script's copies were freed before every use (review host repro); replaced by scores and a fixed pool (`660cc934ce`) |
| Images on by default in SITL (`7bfac255de`) | CI runs every script from an image | Leaves the heap path boards use untested; Andy chose off (`d700df6635`) |
| Pages after the firmware on an H7 | No hwdef change | The bootloader erases the whole firmware for an ECC error there, and an older one leaves the firmware to fault on it; replaced by `SPARE_FLASH_KB` (`afdd663dfd`) |
| Put numeric constants back after a trim | Saves duplicate constants after a trim | Raised the 1500-goto case's build peak 406 -> 444 KB; strings only |
| Skip erasing pages that read as erased (`744440dd65`) | Saves wear when a build fails the same way at every start | Reading an H7 page a power cut left half-written faults; the blind erase recovers. Reverted `0b46e42a10` |
| RAM cache of the busiest functions (`6e2ce82e6e`, with `a1ac438582` routing code and constants through it) | Flash that is slow to execute from (RP2350 XIP) runs its hottest functions from RAM copies | Lucid H7 2026-12-03: slower on every entry, before the rework (up to +60%) and after it (up to +33% against the image). RP2350 2026-12-04: about 1.1 us a call (calls +28%) and a net loss on every mixed workload, winning only where one 14 KB function dominates; its slot hash clusters, and a Fibonacci hash fills the slots but is no better than no cache. Taken out by Andy's decision 2026-12-04, from `609c1a19b7` (see "RP2350 bench") |
| Empty the image build's scanner table at 128 nodes, not 256 | A smaller table at its rehash lowers the build's peak further | RP2350 2026-12-04: 45 KB to build (fails at 42), the same as 256, and 2094 ms against 2079 ms; the peak is then the function being compiled. 256 went in as `51d9533ca1` (see "Fixes measured") |

## Review

Full /pr-review 2026-12-02 at `e3268d3969`: REQUEST CHANGES, 34 findings
from six Claude reviewers and seven Codex cold reads. The material ones:
SITL with scripting disabled did not build; long names compiled as globals
after a trim; ChibiOS could report parameter storage as spare where the
linker and the driver number pages differently; an STM32L4+ erase left the
bank select set (a driver bug, fixed in its own commit `95714a23b4`); a
header cut short by a reset passed as valid; later erases in a build were
not checked against arming. Fixed in nine commits ending `ae49c2f361`.
Round two, 2026-12-02 (Codex audit of round one, Codex cold reads of five
fix commits, a Claude reader of the fix round): the audit found 21 closed
and 9 partial. New must-fixes: images on a board with flash storage, or
with crash dumps in flash, did not build; a file that changed while
compiled kept its code, which the loader ran if its own read failed; a
failed read looked like the end of the file, so a truncated script could
be stored under the whole file's CRC (an AP_Filesystem bug, `2ba6b26c11`);
a flipped bit in a table count could wrap past validation; the SITL flash
accepted writes an H7 refuses; a trim's threshold outlived its function.
Fixed `19ff514bcf` to `ad5f1b14eb`, with the should-fixes (write
protection read from the option bytes, an armed check at every write,
the string hash in the fingerprint, a net call count per cache slot, a
minimum score to copy, the generator deleting other modules).

Answered rather than changed:

- Damage to a complete image's body: the same exposure as the firmware
  itself, which is not checked at run time either. An interrupted build
  leaves no valid header (magic last, page 0 erased first), and on an H7
  the bootloader erases a reserved region with an ECC error.
- Arming between the armed check and an erase: the same check-then-act
  parameter storage uses (`Storage::_flash_erase_ok`).
- The cache pool taken at the first update: a fixed budget the build
  sets, off by default; a fixed pool is what keeps copies from
  fragmenting the heap.
- The script checksum read after loading: master reads it the same way.
- Two SITL instances in one directory, `-w` ignoring an unlink failure,
  `-wC` repeating the wipe: as SITL's `flash.dat` and `eeprom.bin`.
- A storage hole hiding a larger run of spare pages: only where the
  linker and the driver number pages differently.
- Enclosing functions' constants not put back after a trim: stock Lua
  already loses them when a nested function reuses a string.

Round three, 2026-12-02, a quick pass before opening the PR: a Codex
audit of round two's answers (6 closed, 8 partial) and a Codex cold read
of everything since round one, which a false-positive content flag cut
short after it had found the first item below. Fixed as fixups of the
squashed series: the bootloader read SPARE_FLASH_KB as decimal only and
took FLASH_RESERVE_START_KB from its own hwdef, so on a board with storage
before the firmware (MatekF405) it refused the reservation, and with a
hex value it had none while the firmware had one; HAL_USE_EMPTY_STORAGE
with STORAGE_FLASH_PAGE still hit -Werror=undef; arming during an erase
was followed by that chunk's write; the hash probe could not tell
LUAI_HASHLIMIT 6 from 7 (now 256 bytes, distinct for 0 to 8); the image
body had no check value (now FNV-1a over it, checked at every start; one
flipped bit in a host image makes it invalid); the generator deleted any
large_program_*.lua. Left as notes: a file edited and reverted while it
compiles; a constructed cache access pattern that keeps a busy function
from a slot; protection bits a firmware without HAL_FLASH_PROTECTION
leaves.

The H7 bootloader item: a board reserves its spare flash with
`SPARE_FLASH_KB`, and a bootloader built from that hwdef checks it apart
(`e6604dad97`, `e134507294`); since `afdd663dfd` an H7 without the
reservation has no spare pages. An H7 with the reservation and an older
bootloader can still fault on an ECC error a power cut left, as
parameter storage can.

## Local test caveat

As for 35311: Rover.Scripting's MAVLink step, Copter.LuaParamLockdown and
Copter.LuaMAVLinkTarget fail on plain master on this machine (the system
pymavlink is older than master's Lua MAVLink module expects). Every other
scripting autotest passed with images on and off.

## Open

- More H7 hardware: the build ran at boot, before anything flew, so
  erase stalls in flight were not seen; the cache is untested on hardware;
  the bootloader's separate ECC check is untested (the board kept its own
  bootloader). The build needs about the program's size in heap on
  hardware, so for RP2350 the build may want a temporary heap of its own.
- `uploader.py --verify-firmware-is` includes the pages after the firmware
  in its CRC, so an F4 or F7 using them without `SPARE_FLASH_KB` reports a
  CRC mismatch once an image is written.
- macOS SITL cannot map the emulated flash at its fixed address below 4 GB,
  so it has no spare flash; nor can Emscripten, which refuses a nonzero
  mapping hint (2026-12-12 cold read).
- Left from the 2026-12-12 cold reads of the SITL emulation, all
  images-on only: a write makes whole host pages writable to every
  thread for its duration; two SITL instances in one directory share
  `spare_flash.bin`; a failed first `init()` is not retried; grouped
  `-Cw` re-wipes on every reboot, as `-w` does the EEPROM; `sim_vehicle.py`'s
  help for `-w` does not mention the spare flash; a failed wipe only
  warns.
- 2026-12-04: the RP2350 bench below measured the cache on hardware (it
  came out of the PR) and the image build's heap on the RP2350.
- Squashed 2026-12-02 into 15 commits, each building SITL with images on
  and off, and MatekH743 with images and the cache at the HAL and Lua
  commits.

## Files

The RP2350 bench's tools (`tools/rp2350_bench/`) and raw output
(`results/`) are listed in its own section above.

`tools/`: `meas.c` (compiled-code breakdown in 32-bit sizes), `peak.c`
(compile peak against held), `img32.c` (a program's image size on a 32-bit
board), `imgtest.c` (build an image, run plain and from the image, compare;
see `build.sh` for its environment knobs), `cases/` (edge cases, the cache
workload, the long-name repro, round 2's trim, label and cache stress
cases, and `make_trim_cases.py`). Build with `AP=<checkout> tools/build.sh`.
`carve_series.py` cuts the cache (and the code/constants accessors) out of
final-state files, to rebuild the PR's commit series from its final tree.
In the branch: `Tools/scripts/lua_large_program.py` makes the test
programs, `Tools/autotest/arducopter.py` `LuaHeapNeeded` (run by name)
measures, and `ScriptingLuaImage` tests (run by name on a build with
images).
