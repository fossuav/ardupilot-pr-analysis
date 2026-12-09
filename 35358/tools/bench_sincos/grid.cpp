// the CoefficientsTest grid: largest coefficient error against the exact design, as a share of the 6e-7 tolerance
#include <cmath>
#include <cstdio>
#include <initializer_list>
struct C { float b0,b1,b2,a1,a2; };
C design_l(float,float,float,float); C design_h(float,float,float,float);
int main(){
    const float A = 0.1f; double worst[2] = {0, 0}; float wf[2], wr[2], wq[2];
    for (const float Q : {0.5f, 4.0f}) for (const float fs : {1000.0f, 1600.0f, 3200.0f, 8000.0f}) {
        const float ny = 0.5f * fs;
        auto chk = [&](float fc) {
            const double w = 2 * M_PI * double(fc) / double(fs), al = sin(w) / (2 * double(Q)), a0 = 1 + al, A2 = double(A) * A, b1 = -2 * cos(w) / a0;
            const double ex[5] = {(1 + al * A2) / a0, b1, (1 - al * A2) / a0, b1, (1 - al) / a0};
            for (int k = 0; k < 2; k++) { C c = k ? design_h(fs, fc, A, Q) : design_l(fs, fc, A, Q); const float v[5] = {c.b0, c.b1, c.b2, c.a1, c.a2};
                for (int i = 0; i < 5; i++) { double e = fabs(v[i] - ex[i]); if (e > worst[k]) { worst[k] = e; wf[k] = fc; wr[k] = fs; wq[k] = Q; } } }
        };
        for (float fc = 1; fc < ny; fc *= 1.01f) chk(fc);
        chk(nextafterf(ny, 0.0f));
    }
    for (int k = 0; k < 2; k++) printf("%s: worst %.4g (%.1f%% of 6e-7) at %.3f Hz, %.0f Hz, Q %.1f\n", k ? "helper" : "libm  ", worst[k], 100 * worst[k] / 6e-7, wf[k], wr[k], wq[k]);
}
