#include <stddef.h>
#include <stdint.h>
namespace x { void calcTiltErrorVariance(void) {} }
extern "C" void halt_here(void) { for (;;) { } }
// word-at-a-time memset, standing in for the library's
extern "C" void *memset(void *d, int c, size_t n)
{
    uint8_t *p = (uint8_t *)d;
    const uint32_t w = 0x01010101U * (uint8_t)c;
    while (n && ((uintptr_t)p & 3)) { *p++ = c; n--; }
    for (; n >= 4; n -= 4, p += 4) { *(uint32_t *)p = w; }
    while (n--) { *p++ = c; }
    return d;
}
extern "C" void *memcpy(void *d, const void *s, size_t n)
{
    uint8_t *p = (uint8_t *)d;
    const uint8_t *q = (const uint8_t *)s;
    if ((((uintptr_t)p | (uintptr_t)q) & 3) == 0) {
        for (; n >= 4; n -= 4, p += 4, q += 4) { *(uint32_t *)p = *(const uint32_t *)q; }
    }
    while (n--) { *p++ = *q++; }
    return d;
}
