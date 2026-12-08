// Transcriptions of other projects' fast sine and cosine, written out by
// hand from these pinned sources, for measurement only:
//   Betaflight master cd60c52c8347d5c47ebe663e529ebaf356832959,
//     src/main/common/maths.c (GPLv3)
//   INAV c032abc83678f24b2ba27cf9299739389cd77d15,
//     src/main/common/maths.c (GPLv3)
//   CMSIS-DSP v1.18.0, Source/ControllerFunctions/arm_sin_cos_f32.c and
//     Source/FastMathFunctions/arm_sin_f32.c, arm_cos_f32.c,
//     Copyright (c) ARM Limited, Apache License 2.0
// cmsis_table.inc is sinTable_f32 from CMSIS-DSP v1.18.0
// Source/CommonTables/arm_common_tables.c, extracted as data.
#include "cmsis_table.inc"

#define FAST_MATH_TABLE_SIZE 512

// CMSIS-DSP arm_sin_cos_f32: degrees in, 512-entry table, cubic Hermite
static void cmsis_arm_sin_cos_f32(float theta, float *pSinVal, float *pCosVal)
{
    float fract, in;
    uint16_t indexS, indexC;
    float f1, f2, d1, d2;
    float Dn, Df;
    float temp, findex;
    in = theta * 0.00277777777778f;
    if (in < 0.0f) {
        in = -in;
    }
    in = in - (int32_t)in;
    findex = (float)FAST_MATH_TABLE_SIZE * in;
    indexS = ((uint16_t)findex) & 0x1ff;
    indexC = (indexS + (FAST_MATH_TABLE_SIZE / 4)) & 0x1ff;
    fract = findex - (float)indexS;
    f1 =  sinTable_f32[indexC  ];
    f2 =  sinTable_f32[indexC+1];
    d1 = -sinTable_f32[indexS  ];
    d2 = -sinTable_f32[indexS+1];
    Dn = 0.0122718463030f;
    Df = f2 - f1;
    temp = Dn * (d1 + d2) - 2 * Df;
    temp = fract * temp + (3 * Df - (d2 + 2 * d1) * Dn);
    temp = fract * temp + d1 * Dn;
    *pCosVal = fract * temp + f1;
    f1 = sinTable_f32[indexS  ];
    f2 = sinTable_f32[indexS+1];
    d1 = sinTable_f32[indexC  ];
    d2 = sinTable_f32[indexC+1];
    Df = f2 - f1;
    temp = Dn * (d1 + d2) - 2 * Df;
    temp = fract * temp + (3 * Df - (d2 + 2 * d1) * Dn);
    temp = fract * temp + d1 * Dn;
    *pSinVal = fract * temp + f1;
    if (theta < 0.0f) {
        *pSinVal = -*pSinVal;
    }
}

// CMSIS-DSP arm_sin_f32 / arm_cos_f32: radians in, 512-entry table, linear
static float cmsis_table_linear(float in)
{
    int32_t n = (int32_t)in;
    if (in < 0.0f) {
        n--;
    }
    in = in - (float)n;
    float findex = (float)FAST_MATH_TABLE_SIZE * in;
    uint16_t index = (uint16_t)findex;
    if (index >= FAST_MATH_TABLE_SIZE) {
        index = 0;
        findex -= (float)FAST_MATH_TABLE_SIZE;
    }
    const float fract = findex - (float)index;
    const float a = sinTable_f32[index];
    const float b = sinTable_f32[index+1];
    return (1.0f - fract) * a + fract * b;
}
static float cmsis_arm_sin_f32(float x) { return cmsis_table_linear(x * 0.159154943092f); }
static float cmsis_arm_cos_f32(float x) { return cmsis_table_linear(x * 0.159154943092f + 0.25f); }

// Betaflight master sincosf_approx (#14790)
#define BF_M_PIf 3.14159265358979323846f
#define BF_INV_PIO2 (2.0f / BF_M_PIf)
static inline float bf_sin_poly5_r(float r, float s)
{
    const float c0 =  0x1.921f1cp0f;
    const float c1 = -0x1.4a974p-1f;
    const float c2 =  0x1.3db294p-4f;
    return r * ((c2 * s + c1) * s + c0);
}
static inline float bf_cos_poly6_r(float s)
{
    const float d1 = -0x1.3bd39cp0f;
    const float d2 =  0x1.03bp-2f;
    const float d3 = -0x1.4e5eecp-6f;
    return ((d3 * s + d2) * s + d1) * s + 1.0f;
}
static void bf_sincosf_approx(float x, float *out_s, float *out_c)
{
    float t  = x * BF_INV_PIO2;
    float qf = roundf(t);
    int q   = (int)qf;
    float r   = t - qf;
    float s = r * r;
    q &= 3;
    float sb = bf_sin_poly5_r(r, s);
    float cb = bf_cos_poly6_r(s);
    float sv = (q & 1) ? cb  : sb;
    float cv = (q & 1) ? -sb : cb;
    if (q & 2) { sv = -sv; cv = -cv; }
    *out_s = sv;
    *out_c = cv;
}

// Cleanflight-lineage sin_approx: INAV (order 9, FAST_MATH) and
// pre-#14790 Betaflight (order 7, VERY_FAST_MATH)
template <int ORDER>
static float cf_sin_approx(float x)
{
    const float c3 = ORDER == 9 ? -1.666665710e-1f : -1.666568107e-1f;
    const float c5 = ORDER == 9 ?  8.333017292e-3f :  8.312366210e-3f;
    const float c7 = ORDER == 9 ? -1.980661520e-4f : -1.849218155e-4f;
    const float c9 = ORDER == 9 ?  2.600054768e-6f :  0.0f;
    int32_t xint = x;
    if (xint < -32 || xint > 32) return 0.0f;
    while (x >  BF_M_PIf) x -= (2.0f * BF_M_PIf);
    while (x < -BF_M_PIf) x += (2.0f * BF_M_PIf);
    if (x >  (0.5f * BF_M_PIf)) x =  (0.5f * BF_M_PIf) - (x - (0.5f * BF_M_PIf));
    else if (x < -(0.5f * BF_M_PIf)) x = -(0.5f * BF_M_PIf) - ((0.5f * BF_M_PIf) + x);
    float x2 = x * x;
    return x + x * x2 * (c3 + x2 * (c5 + x2 * (c7 + x2 * c9)));
}

static void add_others(std::vector<Impl> &impls)
{
    impls.push_back({"CMSIS arm_sin_cos_f32", [](float x, float &s, float &c) {
        // degrees in, as a caller holding radians would pass it
        cmsis_arm_sin_cos_f32(x * (180.0f / BF_M_PIf), &s, &c); }});
    impls.push_back({"CMSIS arm_sin/cos_f32", [](float x, float &s, float &c) {
        s = cmsis_arm_sin_f32(x); c = cmsis_arm_cos_f32(x); }});
    impls.push_back({"Betaflight sincosf_approx", [](float x, float &s, float &c) {
        bf_sincosf_approx(x, &s, &c); }});
    impls.push_back({"INAV sin/cos_approx (o9)", [](float x, float &s, float &c) {
        s = cf_sin_approx<9>(x); c = cf_sin_approx<9>(x + 0.5f * BF_M_PIf); }});
    impls.push_back({"old BF sin/cos_approx (o7)", [](float x, float &s, float &c) {
        s = cf_sin_approx<7>(x); c = cf_sin_approx<7>(x + 0.5f * BF_M_PIf); }});
}
