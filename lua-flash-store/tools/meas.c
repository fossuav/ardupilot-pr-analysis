/* Load each Lua file given, walk its Proto tree and report what it would
   cost in RAM on a 32-bit ArduPilot target (LUA_32BITS). Counts are taken
   from the real Proto tree; byte sizes are the target's, not the host's. */
#include <stdio.h>
#include <string.h>
#include "lua.h"
#include "lauxlib.h"
#include "lobject.h"
#include "lstate.h"
#include "lfunc.h"

#define T_PROTO 80   /* sizeof(Proto) on 32-bit */
#define T_TVALUE 8
#define T_LOCVAR 12
#define T_UPVDESC 8
#define T_TSTRHDR 16

typedef struct {
    long protos, code, lineinfo, k, p, locvars, upv, blocks;
    long maxfn_code;
    long instr;
} Acc;

#define MAXS 8192
static const TString *seen[MAXS];
static int nseen;
static long str_k, str_dbg;

static void addstr(const TString *s, int dbg)
{
    if (s == NULL) return;
    for (int i = 0; i < nseen; i++) if (seen[i] == s) return;
    if (nseen < MAXS) seen[nseen++] = s;
    long b = T_TSTRHDR + (long)tsslen(s) + 1;
    if (dbg) str_dbg += b; else str_k += b;
}

static void walk(const Proto *f, Acc *a)
{
    a->protos++;
    a->code += f->sizecode * 4;
    a->instr += f->sizecode;
    if (f->sizecode * 4 > a->maxfn_code) a->maxfn_code = f->sizecode * 4;
    a->lineinfo += f->sizelineinfo * 4;
    a->k += f->sizek * T_TVALUE;
    a->p += f->sizep * 4;
    a->locvars += f->sizelocvars * T_LOCVAR;
    a->upv += f->sizeupvalues * T_UPVDESC;
    a->blocks += 1 + (f->sizecode > 0) + (f->sizek > 0) + (f->sizep > 0) +
                 (f->sizelineinfo > 0) + (f->sizelocvars > 0) + (f->sizeupvalues > 0);
    for (int i = 0; i < f->sizek; i++)
        if (ttisstring(&f->k[i])) addstr(tsvalue(&f->k[i]), 0);
    for (int i = 0; i < f->sizelocvars; i++) addstr(f->locvars[i].varname, 1);
    for (int i = 0; i < f->sizeupvalues; i++) addstr(f->upvalues[i].name, 1);
    for (int i = 0; i < f->sizep; i++) walk(f->p[i], a);
}

int main(int argc, char **argv)
{
    Acc tot = {0};
    long tot_strk = 0, tot_strdbg = 0;
    printf("%-34s %6s %6s %6s %6s %6s %6s %6s %6s %6s %5s\n", "script", "protos", "code", "line",
           "k", "locv+u", "strK", "strDbg", "hdr+p", "total", "c+l%");
    for (int n = 1; n < argc; n++) {
        lua_State *L = luaL_newstate();
        if (luaL_loadfile(L, argv[n]) != LUA_OK) {
            fprintf(stderr, "%s: %s\n", argv[n], lua_tostring(L, -1));
            lua_close(L);
            continue;
        }
        const LClosure *cl = clLvalue(L->top - 1);
        Acc a = {0};
        nseen = 0; str_k = 0; str_dbg = 0;
        walk(cl->p, &a);
        long hdr = a.protos * T_PROTO + a.p;
        long total = a.code + a.lineinfo + a.k + a.locvars + a.upv + str_k + str_dbg + hdr;
        const char *b = strrchr(argv[n], '/');
        printf("%-34.34s %6ld %6ld %6ld %6ld %6ld %6ld %6ld %6ld %6ld %4.0f%%\n", b ? b + 1 : argv[n],
               a.protos, a.code, a.lineinfo, a.k, a.locvars + a.upv, str_k, str_dbg, hdr, total,
               100.0 * (a.code + a.lineinfo) / total);
        tot.protos += a.protos; tot.code += a.code; tot.lineinfo += a.lineinfo; tot.k += a.k;
        tot.p += a.p; tot.locvars += a.locvars; tot.upv += a.upv; tot.blocks += a.blocks;
        tot.instr += a.instr;
        if (a.maxfn_code > tot.maxfn_code) tot.maxfn_code = a.maxfn_code;
        tot_strk += str_k; tot_strdbg += str_dbg;
        lua_close(L);
    }
    long hdr = tot.protos * T_PROTO + tot.p;
    long total = tot.code + tot.lineinfo + tot.k + tot.locvars + tot.upv + tot_strk + tot_strdbg + hdr;
    printf("TOTAL protos=%ld code=%ld lineinfo=%ld k=%ld locv=%ld upv=%ld strK=%ld strDbg=%ld hdr=%ld total=%ld blocks=%ld largest_fn_code=%ld\n",
           tot.protos, tot.code, tot.lineinfo, tot.k, tot.locvars, tot.upv, tot_strk, tot_strdbg, hdr, total,
           tot.blocks, tot.maxfn_code);
    printf("code+lineinfo = %.1f%% of proto tree; + debug names = %.1f%%\n",
           100.0 * (tot.code + tot.lineinfo) / total,
           100.0 * (tot.code + tot.lineinfo + tot.locvars + tot.upv + tot_strdbg) / total);
    return 0;
}
