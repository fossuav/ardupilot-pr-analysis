#!/bin/sh
# Build the host tools against an ArduPilot checkout's Lua sources:
#   AP=<path to the checkout> ./build.sh
# meas, peak and img32 size compiled code; imgtest builds an image of the
# files given and runs each from a plain state and from the image.
set -e
L=${AP:?set AP to an ArduPilot checkout}/libraries/AP_Scripting/lua/src
cd "$(dirname "$0")"
SRCS="lapi lauxlib lbaselib lbitlib lcode lctype ldebug ldo ldump lfunc lgc limage llex lmem lobject lopcodes lparser lstate lstring ltable ltm lundump lvm lzio linit lmathlib lstrlib ltablib lutf8lib liolib loslib lcorolib ldblib"
SOURCES=$(for s in $SRCS; do echo $L/$s.c; done)
FLAGS="-O1 -g -w -DLUA_32BITS -DAP_SCRIPTING_LUA_IMAGE_ENABLED=1 -DLUA_IMAGE_CACHE=8192 -Ishim -I$L"
for t in meas peak img32; do gcc $FLAGS -o $t $t.c stubs.c $SOURCES -lm; done
# imgtest with Lua's own asserts and API checks, and sanitizers
gcc $FLAGS -DLUA_USE_APICHECK -Dlua_assert=assert -include assert.h \
    -fsanitize=address,undefined -o imgtest imgtest.c stubs.c $SOURCES -lm
# LP_RUNS=n runs a returned function n times, as ArduPilot runs a script,
# updating the image cache between runs; LP_HOOK=1 adds a line hook;
# LP_PAUSE sets the build's GC pause; LP_CAP limits the image's size
