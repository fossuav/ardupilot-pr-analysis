// coefficient error against the exact design, libm against sincosf_fast, and stability over every float omega
#include <cmath>
#include <cstdio>
#include <random>
#include <initializer_list>
struct C { float b0, b1, b2, a1, a2; };
float omega_of(float fs, float fc); C design_libm(float, float, float); C design_fast(float, float, float);
static bool stable(const C &c) { return fabs(double(c.a2)) < 1 && fabs(double(c.a1)) < 1 + double(c.a2); }
int main(int argc, char **)
{
    std::mt19937_64 rg(2026); std::uniform_real_distribution<double> u(0, 1);
    const float rates[] = {400, 1000, 2000, 3201, 4000, 8000};
    const int N = 4000000; double mx[2][5] = {}, ss[2] = {}; long further[2] = {}, uns[2] = {};
    for (int n = 0; n < N; n++) {
        const float fs = rates[rg() % 6]; const float fc = exp(log(5.0) + u(rg) * (log(0.49 * fs) - log(5.0)));
        const float Q = 1 + u(rg) * 99, att = 15 + u(rg) * 45, A = powf(10, -att / 40.0f);
        const double w = 2 * M_PI * double(fc) / double(fs), al = sin(w) / (2 * double(Q)), a0 = 1 + al, A2 = double(A) * A, b1 = -2 * cos(w) / a0;
        const double ex[5] = {(1 + al * A2) / a0, b1, (1 - al * A2) / a0, b1, (1 - al) / a0};
        const float om = omega_of(fs, fc); C c[2] = {design_libm(om, A, Q), design_fast(om, A, Q)}; double e2[2] = {};
        for (int k = 0; k < 2; k++) { const float v[5] = {c[k].b0, c[k].b1, c[k].b2, c[k].a1, c[k].a2};
            for (int i = 0; i < 5; i++) { const double e = fabs(v[i] - ex[i]); mx[k][i] = fmax(mx[k][i], e); e2[k] += e * e; }
            ss[k] += (v[1] - ex[1]) * (v[1] - ex[1]); uns[k] += !stable(c[k]); }
        if (e2[1] > e2[0]) further[1]++; else if (e2[0] > e2[1]) further[0]++;
    }
    const char *nm[5] = {"b0", "b1", "b2", "a1", "a2"};
    for (int k = 0; k < 2; k++) { printf("%s: max error", k ? "fast" : "libm"); for (int i = 0; i < 5; i++) printf(" %s %.3g", nm[i], mx[k][i]); printf("; b1 RMS %.3g; further from exact in %.2f%% of sets; unstable %ld\n", sqrt(ss[k] / N), 100.0 * further[k] / N, uns[k]); }
    if (argc > 1) {
        for (const float Q : {0.5f, 11.7f, 100.0f}) { long d = 0, ul = 0, uf = 0, n = 0;
            for (float w = 1e-7f; w <= 3.14159274f; w = nextafterf(w, 4.0f)) { const bool sl = stable(design_libm(w, 0.1f, Q)), sf = stable(design_fast(w, 0.1f, Q)); ul += !sl; uf += !sf; d += sl != sf; n++; }
            printf("Q %.1f: %ld float omegas from 1e-7 to pi; unstable libm %ld, fast %ld; differing verdicts %ld\n", Q, n, ul, uf, d); }
    }
}
