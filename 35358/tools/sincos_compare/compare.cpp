// Accuracy of candidate float sine/cosine implementations, and what each
// does to an ArduPilot notch: its centre, and its depth at the design
// centre with coefficients calculated as NotchFilter::init does.
// helper.inc is calculate_sinf_cosf() from #35358 at bd5a581d84.
// Build and run: g++ -O2 -ffp-contract=off -o compare compare.cpp && ./compare
// The "max ulp" column means nothing for the approximations: their error
// near the zeros of sine and cosine is huge in ulp and harmless in a notch.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cfloat>
#include <vector>
#include <functional>

#include "helper.inc"      // calculate_sinf_cosf from the PR


struct Impl {
    const char *name;
    std::function<void(float, float&, float&)> f;
};

#include "others.inc"      // other projects' fast sine/cosine

static double ulp_of(float ref)
{
    float a = fabsf(ref);
    if (a < FLT_MIN) {
        return ldexp(1.0, -149);
    }
    int e;
    frexpf(a, &e);
    return ldexp(1.0, e - 24);
}

int main()
{
    std::vector<Impl> impls = {
        {"glibc sinf/cosf", [](float x, float &s, float &c) { s = sinf(x); c = cosf(x); }},
        {"PR helper", [](float x, float &s, float &c) { calculate_sinf_cosf(x, s, c); }},
    };
    add_others(impls);
    // not an implementation: exact values each pushed by ST's stated worst
    // residual for CORDIC in q1.31 with 24 iterations (AN5325), the cosine
    // towards the larger centre error
    impls.push_back({"model: CORDIC 1.9e-6 bound", [](float x, float &s, float &c) {
        s = (float)(sin((double)x) - 1.9e-6); c = (float)(cos((double)x) + 1.9e-6); }});

    // the harmonic notch caps its centre at 0.48 of the sample rate, so
    // omega stays below 0.96 pi
    printf("%-28s %12s %12s %12s %8s\n", "every float, 1e-4 to 0.96pi", "sin rel", "sin abs", "cos abs", "max ulp");
    for (auto &im : impls) {
        double max_sr = 0, max_sa = 0, max_ca = 0, max_u = 0;
        for (float x = 1e-4f; x <= (float)(0.96 * M_PI); x = nextafterf(x, 4.0f)) {
            float s, c;
            im.f(x, s, c);
            const double rs = sin((double)x), rc = cos((double)x);
            const double es = fabs(s - rs), ec = fabs(c - rc);
            max_sr = fmax(max_sr, es / fabs(rs));
            max_sa = fmax(max_sa, es);
            max_ca = fmax(max_ca, ec);
            max_u = fmax(max_u, fmax(es / ulp_of((float)rs), ec / ulp_of((float)rc)));
        }
        printf("%-28s %12.2e %12.2e %12.2e %8.1f\n", im.name, max_sr, max_sa, max_ca, max_u);
    }

    // centre frequency realised by b1 = -2 cos(omega), as in NotchFilter
    // the notch's zeros sit at acos(-b1/2), so a cosine error moves the centre
    printf("\nnotch centre error from cos(omega), worst over centres 10 Hz to 0.45 fs, Hz\n");
    printf("%-28s", "");
    const float rates[] = {1000, 2000, 4000, 8000};
    for (float fs : rates) {
        printf(" %10.0f", fs);
    }
    printf("\n");
    for (auto &im : impls) {
        printf("%-28s", im.name);
        for (float fs : rates) {
            double worst = 0;
            for (double fc = 10; fc < 0.45 * fs; fc += 0.37) {
                const float omega = 2.0 * M_PI * (float)fc / fs;
                float s, c;
                im.f(omega, s, c);
                const float b1 = -2.0f * c;
                const double centre = acos(-(double)b1 * 0.5) * fs / (2 * M_PI);
                // compare with the exact cosine of the same float omega, so the
                // shared rounding of omega itself is not counted
                const double centre_exact = (double)omega * fs / (2 * M_PI);
                worst = fmax(worst, fabs(centre - centre_exact));
            }
            printf(" %10.4f", worst);
        }
        printf("\n");
    }

    // gain at the design centre of an ArduPilot notch with its coefficients
    // calculated as NotchFilter::init does, in float, and evaluated in double
    struct Case { const char *name; float att_dB; float bw_ratio; };
    const Case cases[] = {{"40 dB, BW = centre/2 (defaults)", 40, 0.5f},
                          {"60 dB, BW = centre/4", 60, 0.25f}};
    for (const auto &cs : cases) {
        printf("\nworst gain at the design centre, dB, %s (exact design %.0f dB)\n", cs.name, -cs.att_dB);
        printf("%-28s", "");
        for (float fs : rates) {
            printf(" %10.0f", fs);
        }
        printf("\n");
        for (auto &im : impls) {
            printf("%-28s", im.name);
            for (float fs : rates) {
                double worst = -1000;
                for (double fcd = 20; fcd < 0.45 * fs; fcd += 0.37) {
                    const float fc = fcd;
                    const float bw = fc * cs.bw_ratio;
                    const float A = powf(10, -cs.att_dB / 40.0f);
                    const float octaves = log2f(fc / (fc - bw / 2.0f)) * 2.0f;
                    const float Q = sqrtf(powf(2, octaves)) / (powf(2, octaves) - 1.0f);
                    const float omega = 2.0f * (float)M_PI * fc / fs;
                    float s, c;
                    im.f(omega, s, c);
                    const float alpha = s / (2 * Q);
                    float b0 = 1.0f + alpha * A * A, b1 = -2.0f * c, b2 = 1.0f - alpha * A * A;
                    float a1 = b1, a2 = 1.0f - alpha;
                    const float a0_inv = 1.0f / (1.0f + alpha);
                    b0 *= a0_inv; b1 *= a0_inv; b2 *= a0_inv; a1 *= a0_inv; a2 *= a0_inv;
                    // evaluate at the exact design centre
                    const double w = 2 * M_PI * fcd / fs;
                    const double cr1 = cos(w), ci1 = -sin(w), cr2 = cos(2 * w), ci2 = -sin(2 * w);
                    const double nr = b0 + b1 * cr1 + b2 * cr2, ni = b1 * ci1 + b2 * ci2;
                    const double dr = 1 + a1 * cr1 + a2 * cr2, di = a1 * ci1 + a2 * ci2;
                    const double g = 10 * log10((nr * nr + ni * ni) / (dr * dr + di * di));
                    worst = fmax(worst, g);
                }
                printf(" %10.1f", worst);
            }
            printf("\n");
        }
    }
    return 0;
}
