#pragma once
#include <stdint.h>
#include <math.h>

namespace NS {
typedef FT ftype;
typedef ftype Matrix24[24][24];
static inline ftype sq(ftype x) { return x*x; }
static inline ftype constrain_ftype(ftype v, ftype lo, ftype hi) { return v < lo ? lo : (v > hi ? hi : v); }

struct CovIn {
    ftype q0, q1, q2, q3;
    ftype dax, day, daz, dax_b, day_b, daz_b;
    ftype dvx, dvy, dvz, dvx_b, dvy_b, dvz_b;
    ftype daxVar, dayVar, dazVar, dvxVar, dvyVar, dvzVar;
    ftype dt;
};

void calcTiltErrorVariance(void);
void cov_native(const CovIn &in, Matrix24 &Pmut, Matrix24 &nextP, uint8_t stateIndexLim, bool quatCovResetOnly);
void cov_loop(const CovIn &in, Matrix24 &Pmut, Matrix24 &nextP, uint8_t stateIndexLim, bool quatCovResetOnly);
}
