/* For each Lua file: source size, Lua heap peak while parsing text, heap
   held once loaded, and the peak when loading the same chunk as bytecode.
   Host is 64-bit, so absolute bytes are inflated; the ratios are the point. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include "lua.h"
#include "lauxlib.h"

static long cur, peak;

static void *count_alloc(void *ud, void *ptr, size_t osize, size_t nsize)
{
    (void)ud;
    if (ptr == NULL) osize = 0;
    if (nsize == 0) { free(ptr); cur -= osize; return NULL; }
    void *p = realloc(ptr, nsize);
    if (p) { cur += (long)nsize - (long)osize; if (cur > peak) peak = cur; }
    return p;
}

typedef struct { char *b; size_t n, cap; } Buf;
static int writer(lua_State *L, const void *p, size_t sz, void *ud)
{
    (void)L;
    Buf *b = ud;
    if (b->n + sz > b->cap) { b->cap = (b->n + sz) * 2; b->b = realloc(b->b, b->cap); }
    memcpy(b->b + b->n, p, sz); b->n += sz;
    return 0;
}

int main(int argc, char **argv)
{
    long ts = 0, tpt = 0, tst = 0, tpb = 0;
    printf("%-30s %7s %8s %8s %8s %6s %6s\n", "script", "src", "peakTxt", "held", "peakBin", "pT/h", "pB/h");
    for (int n = 1; n < argc; n++) {
        struct stat st; stat(argv[n], &st);
        cur = peak = 0;
        lua_State *L = lua_newstate(count_alloc, NULL);
        lua_gc(L, LUA_GCSTOP, 0);
        long base = cur; peak = cur;
        if (luaL_loadfile(L, argv[n]) != LUA_OK) { lua_close(L); continue; }
        long peak_txt = peak - base;
        lua_gc(L, LUA_GCRESTART, 0); lua_gc(L, LUA_GCCOLLECT, 0);
        long held = cur - base;
        Buf b = {0};
        lua_dump(L, writer, &b, 0);
        lua_close(L);

        cur = peak = 0;
        L = lua_newstate(count_alloc, NULL);
        lua_gc(L, LUA_GCSTOP, 0);
        base = cur; peak = cur;
        if (luaL_loadbuffer(L, b.b, b.n, "x") != LUA_OK) fprintf(stderr, "bin load: %s (dump %zu bytes)\n", lua_tostring(L, -1), b.n);
        long peak_bin = peak - base;
        lua_close(L); free(b.b);

        const char *s = strrchr(argv[n], '/');
        printf("%-30.30s %7ld %8ld %8ld %8ld %6.2f %6.2f\n", s ? s + 1 : argv[n], (long)st.st_size,
               peak_txt, held, peak_bin, (double)peak_txt / held, (double)peak_bin / held);
        ts += st.st_size; tpt += peak_txt; tst += held; tpb += peak_bin;
    }
    printf("TOTAL src=%ld peakTxt=%ld held=%ld peakBin=%ld  held/src=%.2f peakTxt/held=%.2f\n",
           ts, tpt, tst, tpb, (double)tst / ts, (double)tpt / tst);
    return 0;
}
