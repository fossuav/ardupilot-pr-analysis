// Does glibc's sincosf() return exactly what its sinf() and cosf() return? Every float from 1e-4 to pi.
#define _GNU_SOURCE
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
float (*volatile fs)(float) = sinf;
float (*volatile fc)(float) = cosf;
void (*volatile fsc)(float, float *, float *) = sincosf;
int main(void)
{
    float x = 1e-4f;
    const float end = 3.14159274f;
    uint64_t n = 0, ds = 0, dc = 0;
    while (x <= end) {
        float s, c;
        fsc(x, &s, &c);
        float s1 = fs(x), c1 = fc(x);
        ds += memcmp(&s, &s1, 4) != 0;
        dc += memcmp(&c, &c1, 4) != 0;
        n++;
        x = nextafterf(x, 4.0f);
    }
    printf("%llu floats, sin differs %llu, cos differs %llu\n", (unsigned long long)n, (unsigned long long)ds, (unsigned long long)dc);
    return 0;
}
