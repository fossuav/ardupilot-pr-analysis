#include <stdlib.h>
int lua_get_current_env_ref() { return 0; }
const char* lua_get_modules_path() { return "./"; }
void lua_abort(void) { abort(); }
#include "lua.h"
int luaopen_package(lua_State *L) { (void)L; return 0; }
static void *l_alloc(void *ud, void *ptr, size_t osize, size_t nsize) {
  (void)ud; (void)osize;
  if (nsize == 0) { free(ptr); return NULL; }
  return realloc(ptr, nsize);
}
lua_State *luaL_newstate(void) { return lua_newstate(l_alloc, NULL); }
#include <stdio.h>
/* host stand-in for the firmware's CRC: an FNV hash of the file */
unsigned int lua_image_file_key(const char *filename)
{
    FILE *f = fopen(filename, "rb");
    unsigned int h = 2166136261U;
    int c;
    if (f == NULL) return 0;
    while ((c = fgetc(f)) != EOF) { h ^= (unsigned char)c; h *= 16777619U; }
    fclose(f);
    return h;
}
