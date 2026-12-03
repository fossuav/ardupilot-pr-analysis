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
for scripting, generic to any board.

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
  (`lua/src/lparser.c` trimscanner).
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
  from (RP2350 XIP).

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
  so it has no spare flash.
- Squashed 2026-12-02 into 15 commits, each building SITL with images on
  and off, and MatekH743 with images and the cache at the HAL and Lua
  commits.

## Files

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
