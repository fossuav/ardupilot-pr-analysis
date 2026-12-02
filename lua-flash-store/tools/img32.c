/* Size of a file's image on a 32-bit board: every object and array starts
   on an 8-byte boundary, strings are written once, and the image carries a
   string table, the permanent strings and a file list. */
#include <stdio.h>
#include <string.h>
#include "lua.h"
#include "lauxlib.h"
#include "lobject.h"
#include "lstate.h"

#define AL(x) (((x) + 7) & ~7L)
static const TString *seen[16384];
static int nseen;
static long total, objects;

static void str(const TString *s)
{
    if (!s) return;
    for (int i = 0; i < nseen; i++) if (seen[i] == s) return;
    seen[nseen++] = s;
    total += AL(16 + (long)tsslen(s) + 1); objects++;
}
static void arr(long n) { if (n) { total += AL(n); objects++; } }

static void walk(const Proto *f)
{
    for (int i = 0; i < f->sizep; i++) walk(f->p[i]);
    for (int i = 0; i < f->sizek; i++) if (ttisstring(&f->k[i])) str(tsvalue(&f->k[i]));
    for (int i = 0; i < f->sizelocvars; i++) str(f->locvars[i].varname);
    for (int i = 0; i < f->sizeupvalues; i++) str(f->upvalues[i].name);
    str(f->source);
    arr(4L * f->sizecode); arr(4L * f->sizelineinfo); arr(8L * f->sizek);
    arr(12L * f->sizelocvars); arr(8L * f->sizeupvalues); arr(4L * f->sizep);
    total += AL(80); objects++;
}

int main(int argc, char **argv)
{
    lua_State *L = luaL_newstate();
    for (int i = 1; i < argc; i++) {
        if (luaL_loadfile(L, argv[i]) != LUA_OK) { fprintf(stderr, "%s\n", lua_tostring(L, -1)); continue; }
        walk(clLvalue(L->top - 1)->p);
        lua_pop(L, 1);
    }
    long body = total;
    total += 256 + 2048 * 4 + 64 * 12 + 50 * AL(16 + 12);  /* header, buckets, entries, permanent strings */
    printf("objects %ld, code and strings %ld B, image about %ld KB\n", objects, body, total / 1024);
    return 0;
}
