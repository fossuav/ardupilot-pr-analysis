/* Host test of Lua images: build an image of the files given, then run
   each file once from a plain state and once from the image, and report
   the heap each state holds. Output from the two runs should match. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"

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

static unsigned char *region;
static size_t region_size = 4 * 1024 * 1024;

/* staged flash writer, as lua_image.cpp's, with write-once checking */
#define CHUNK 256
static unsigned char chunk[CHUNK];
static size_t chunk_off;
static int dirty;
static unsigned char written[4 * 1024 * 1024 / 32];
static unsigned char joined[64];

static int flush(void)
{
    if (!dirty) return 0;
    for (size_t w = 0; w < CHUNK; w += 32) {
        size_t word = (chunk_off + w) / 32;
        if (memcmp(region + chunk_off + w, chunk + w, 32) == 0) continue;
        if (written[word]) {
            fprintf(stderr, "rewrite of flash word at %zu\n", chunk_off + w);
            abort();
        }
        memcpy(region + chunk_off + w, chunk + w, 32);
        written[word] = 1;
    }
    dirty = 0;
    return 0;
}

static int rwrite(void *ud, size_t off, const void *data, size_t len)
{
    (void)ud;
    const unsigned char *d = data;
    while (len > 0) {
        size_t start = off & ~(size_t)(CHUNK - 1);
        if (start != chunk_off) {
            flush();
            chunk_off = start;
            memset(chunk, 0xFF, CHUNK);
        }
        size_t n = len < CHUNK - (off - start) ? len : CHUNK - (off - start);
        memcpy(chunk + off - start, d, n);
        dirty = 1;
        off += n; d += n; len -= n;
    }
    return 0;
}

static const void *rread(void *ud, size_t off, size_t len)
{
    (void)ud;
    if (!dirty || off + len <= chunk_off) return region + off;
    if (off >= chunk_off) return chunk + (off - chunk_off);
    size_t in_flash = chunk_off - off;
    memcpy(joined, region + off, in_flash);
    memcpy(joined + in_flash, chunk, len - in_flash);
    return joined;
}

static int build(lua_State *L)
{
    int argc = (int)lua_tointeger(L, 1);
    char **argv = (char **)lua_touserdata(L, 2);
    size_t cap = getenv("LP_CAP") ? (size_t)atoi(getenv("LP_CAP")) : region_size;
    lua_ImageWriter w = { region, cap, rwrite, rread, NULL };
    lua_settop(L, 0);
    if (getenv("LP_PAUSE"))
        lua_gc(L, LUA_GCSETPAUSE, atoi(getenv("LP_PAUSE")));
    lua_imagebegin(L, &w, 1024, 64, 7);
    for (int i = 1; i < argc; i++)
        lua_imagefile(L, 1, argv[i]);
    for (int i = 1; i < argc; i++) {
        if (lua_imagefull(L, 1)) {
            lua_pushnil(L);
        } else if (luaL_loadfile(L, argv[i]) != LUA_OK) {
            fprintf(stderr, "build: %s\n", lua_tostring(L, -1));
            lua_pop(L, 1);
            lua_pushnil(L);
        }
        int in = lua_imageadd(L, 1, argv[i], lua_image_file_key(argv[i]));
        fprintf(stderr, "build: %s %s\n", argv[i], in ? "in image" : "not in image");
        lua_gc(L, LUA_GCCOLLECT, 0);
    }
    lua_pushinteger(L, (lua_Integer)lua_imagefinish(L, 1, 0));
    flush();
    return 1;
}

static int gc_collect(lua_State *L)
{
    lua_gc(L, LUA_GCCOLLECT, 0);
    return 0;
}

static int host_print(lua_State *L)
{
    int n = lua_gettop(L);
    for (int i = 1; i <= n; i++) {
        printf("%s%s", i > 1 ? " " : "", luaL_tolstring(L, i, NULL));
        lua_pop(L, 1);
    }
    printf("\n");
    return 0;
}

static long line_sum;
static void line_hook(lua_State *L, lua_Debug *ar)
{
    lua_getinfo(L, "l", ar);
    line_sum += ar->currentline;
}

static void run_all(lua_State *L, int argc, char **argv, const char *tag)
{
    luaL_openlibs(L);
    lua_register(L, "gc_collect", gc_collect);
    lua_register(L, "print", host_print);
    luaL_dostring(L, "gcs = { send_text = function(_, s) print('gcs: ' .. s) end }");
    for (int i = 1; i < argc; i++) {
        printf("== %s %s\n", tag, argv[i]);
        if (luaL_loadfile(L, argv[i]) != LUA_OK || lua_pcall(L, 0, 1, 0) != LUA_OK) {
            printf("error: %s\n", lua_tostring(L, -1));
            lua_pop(L, 1);
            continue;
        }
        /* run what it returned repeatedly, as ArduPilot runs a script's
           update, letting the image cache move functions between runs */
        int runs = getenv("LP_RUNS") ? atoi(getenv("LP_RUNS")) : 0;
        line_sum = 0;
        if (getenv("LP_HOOK"))
            lua_sethook(L, line_hook, LUA_MASKLINE, 0);
        for (int r = 0; r < runs && lua_isfunction(L, -1); r++) {
            if (lua_pcall(L, 0, 1, 0) != LUA_OK) {
                printf("run error: %s\n", lua_tostring(L, -1));
                break;
            }
#if LUA_IMAGE_CACHE > 0
            lua_imagecacheupdate(L);
#endif
        }
        lua_sethook(L, NULL, 0, 0);
        if (runs > 0)
            printf("line sum %ld\n", line_sum);
#if LUA_IMAGE_CACHE > 0
        fprintf(stderr, "%s cache on\n", tag);
#endif
        lua_setglobal(L, "keep_last_result");
    }
    lua_gc(L, LUA_GCCOLLECT, 0);
    lua_gc(L, LUA_GCCOLLECT, 0);
}

int main(int argc, char **argv)
{
    region = malloc(region_size);
    memset(region, 0xFF, region_size);
    memset(chunk, 0xFF, CHUNK);

    cur = peak = 0;
    lua_State *B = lua_newimagestate(count_alloc, NULL, NULL);
    lua_pushcfunction(B, build);
    lua_pushinteger(B, argc);
    lua_pushlightuserdata(B, argv);
    if (lua_pcall(B, 2, 1, 0) != LUA_OK) {
        fprintf(stderr, "build failed: %s\n", lua_tostring(B, -1));
        return 1;
    }
    size_t size = (size_t)lua_tointeger(B, -1);
    long build_peak = peak;
    lua_close(B);
    fprintf(stderr, "image %zu bytes, valid=%d, entries=%u, build peak %ld\n", size,
            lua_imagevalid(region, 7, region_size), lua_imagecount(region), build_peak);
    if (getenv("LP_CORRUPT")) {
        /* flip one bit of the image body and check it is no longer valid */
        size_t at = (size_t)atol(getenv("LP_CORRUPT"));
        region[at] ^= 0x10;
        fprintf(stderr, "flipped a bit at %zu: valid=%d\n", at, lua_imagevalid(region, 7, region_size));
        region[at] ^= 0x10;
        fprintf(stderr, "restored: valid=%d\n", lua_imagevalid(region, 7, region_size));
    }

    cur = peak = 0;
    lua_State *P = lua_newstate(count_alloc, NULL);
    run_all(P, argc, argv, "plain");
    long plain_held = cur, plain_peak = peak;
    lua_close(P);

    cur = peak = 0;
    lua_State *I = lua_newimagestate(count_alloc, NULL, region);
    run_all(I, argc, argv, "image");
    long image_held = cur, image_peak = peak;
    lua_close(I);

    fprintf(stderr, "plain: held %ld peak %ld\nimage: held %ld peak %ld\nafter close: %ld\n",
            plain_held, plain_peak, image_held, image_peak, cur);
    return 0;
}
