### Summary

If the SD card fails part way through reading a Lua script, the script still loads: whatever was read before the failure is compiled as though it were the whole file, and may well be valid Lua. A script's `io.read()` likewise sees a short file rather than an error. The stdio shim scripting uses set only the end-of-file flag when a read failed; it now sets the error flag, which Lua's loader and `io.read()` already check.

### Classification & Testing (check all that apply and add your own)

- [x] Tested manually, description below (e.g. SITL)

SITL uses the same shim: `Rover.ScriptingMAVLink` (which reads a module with `io.open()` and `file:read('a')`), `Copter.ScriptParamRegistration` and `Copter.ScriptingFlipMode` pass, and MatekH743 builds. A failed read needs an SD card that fails mid-read, so the error path itself is not exercised.

### Description

Lua's `luaL_loadfilex()` returns `LUA_ERRFILE` when `ferror()` is set after compiling (`lauxlib.c`), and `io.read()` checks `ferror()` too (`liolib.c`); with only the end-of-file flag set, both took a failed read for the end of the file. Scripting is the only user of these functions (`lprefix.h`).

The second commit puts the rest of the shim right while it is open: `feof()` returned the error flag, `clearerr()` left the end-of-file flag set, and a read of no bytes set it in the middle of a file. Lua's loader ends a chunk on a read of no bytes either way, so that commit changes what `feof()` reports, not what the loader does. `fgets()` still cannot tell the end of a file from an error, as `AP_Filesystem::fgets()` returns false for both; nothing in scripting calls it.
