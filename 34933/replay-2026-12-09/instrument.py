#!/usr/bin/env python3
"""Instrument EKF3's FinishFusion() for Replay, without changing what it computes.

Each call to FinishFusion() writes one CSV row: the IMU sample time, the core,
the calling function, whether the update was refused (and on which state),
and whether P is positive definite afterwards (LDL^T on the correlation
matrix, so the test is scale-free). Output goes to $FF_CSV, or ff.csv in the
working directory.

usage: instrument.py WORKTREE     (undo with: git checkout -- libraries/AP_NavEKF3)
"""
import glob
import os
import re
import sys

wt = sys.argv[1]
d = os.path.join(wt, "libraries/AP_NavEKF3")


def patch(path, old, new):
    s = open(path).read()
    if s.count(old) != 1:
        sys.exit("%s: anchor found %d times: %r" % (path, s.count(old), old[:60]))
    open(path, "w").write(s.replace(old, new))


# header: a tagging wrapper and the logger
patch(os.path.join(d, "AP_NavEKF3_core.h"),
      "    bool FinishFusion(ftype innov, bool force = false);\n",
      "    bool FinishFusion(ftype innov, bool force = false);\n"
      "    bool FinishFusionT(const char *fn, ftype innov, bool force = false) { ff_fn = fn; return FinishFusion(innov, force); }\n"
      "    const char *ff_fn;\n"
      "    void ff_log(bool refused, int state);\n")

# callers: tag each call with the calling function
n_calls = 0
for path in glob.glob(os.path.join(d, "*.cpp")):
    s = open(path).read()
    s2, k = re.subn(r"(?<![:\w])FinishFusion\(", "FinishFusionT(__func__, ", s)
    if k:
        open(path, "w").write(s2)
        n_calls += k
if n_calls != 10:
    sys.exit("expected 10 FinishFusion() call sites, patched %d" % n_calls)

core = os.path.join(d, "AP_NavEKF3_core.cpp")
patch(core,
      "            if (KHP[s][s] > P[s][s]) {\n                return true;\n",
      "            if (KHP[s][s] > P[s][s]) {\n                ff_log(true, s);\n                return true;\n")
patch(core,
      "    ConstrainVariances(); // can change statesArray!!\n\n    return false;\n}",
      "    ConstrainVariances(); // can change statesArray!!\n\n    ff_log(false, -1);\n    return false;\n}")

open(core, "a").write(r'''
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
void NavEKF3_core::ff_log(bool refused, int state)
{
    static FILE *f;
    if (f == nullptr) {
        const char *name = getenv("FF_CSV");
        f = fopen(name ? name : "ff.csv", "w");
        if (f == nullptr) {
            return;
        }
        fprintf(f, "t_ms,core,fn,refused,state,pd,minpiv\n");
    }
    const int n = stateIndexLim + 1;
    double A[24][24];
    double s[24];
    bool diag_ok = true;
    for (int i = 0; i < n; i++) {
        const double v = P[i][i];
        if (!(v > 0)) {
            diag_ok = false;
        }
        s[i] = v > 0 ? 1.0 / sqrt(v) : 0.0;
    }
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            A[i][j] = double(P[i][j]) * s[i] * s[j];
        }
    }
    // LDL^T: the smallest pivot is negative exactly when P is indefinite
    double L[24][24] = {};
    double D[24];
    double minpiv = 1e30;
    for (int j = 0; j < n; j++) {
        double dj = A[j][j];
        for (int k = 0; k < j; k++) {
            dj -= L[j][k] * L[j][k] * D[k];
        }
        D[j] = dj;
        if (dj < minpiv) {
            minpiv = dj;
        }
        for (int i = j + 1; i < n; i++) {
            double v = A[i][j];
            for (int k = 0; k < j; k++) {
                v -= L[i][k] * L[j][k] * D[k];
            }
            L[i][j] = (fabs(dj) > 1e-300) ? v / dj : 0.0;
        }
    }
    const int pd = (diag_ok && minpiv > 0) ? 1 : 0;
    fprintf(f, "%u,%u,%s,%d,%d,%d,%.6g\n", unsigned(imuSampleTime_ms), unsigned(core_index),
            ff_fn ? ff_fn : "?", refused ? 1 : 0, state, pd, minpiv);
}
''')
print("instrumented: %d call sites, FinishFusion refusal and success paths" % n_calls)
