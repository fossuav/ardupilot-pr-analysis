"""Port the PR's high-g block to the SFD topup8 tree, then rewrite its variance lines to variant A (separate gates) or B (half the horizontal cap). Run in the topup8 worktree; restore with git checkout afterwards."""
import re, sys
variant = sys.argv[1]
ren = lambda t: t.replace('GpsHighGVelCheck', 'GpsHighGDeweight').replace('EK3_FEATURE_GPS_HIGH_G_VEL_CHECK', 'EK3_FEATURE_GPS_HIGH_G_DEWEIGHT')
import os
pr = open(os.path.join(os.environ['AP_WORKTREE'], 'libraries/AP_NavEKF3/AP_NavEKF3_PosVelFusion.cpp')).read()  # the PR worktree
newblock = ren(re.search(r'#if EK3_FEATURE_GPS_HIGH_G_VEL_CHECK\n// EK3_OPTIONS GpsHighGVelCheck: how long.*?#endif // EK3_FEATURE_GPS_HIGH_G_VEL_CHECK\n', pr, re.S).group(0))
body_old = """    const float lagErrNESq = gpsHighG.lagErr.xy().length_squared();
    if (lagErrNESq > sq(GPS_HIGH_G_MIN_ERR_MPS)) {
        varNE = MIN(spdAccVar, ftype(0.5f * lagErrNESq));
    }
    if (gpsHighG.velObsD && (fabsF(gpsHighG.lagErr.z) > GPS_HIGH_G_MIN_ERR_MPS)) {
        varD = MIN(spdAccVar, ftype(sq(gpsHighG.lagErr.z)));
    }
"""
assert newblock.count(body_old) == 1
if variant == 'A':  # separate gates, full horizontal cap
    body = body_old.replace("0.5f * lagErrNESq", "lagErrNESq")
elif variant == 'B':  # shared gate, halved horizontal cap
    body = """    const float lagErrNESq = gpsHighG.lagErr.xy().length_squared();
    if ((lagErrNESq <= sq(GPS_HIGH_G_MIN_ERR_MPS)) && (fabsF(gpsHighG.lagErr.z) <= GPS_HIGH_G_MIN_ERR_MPS)) {
        return;
    }
    varNE = MIN(spdAccVar, ftype(0.5f * lagErrNESq));
    if (gpsHighG.velObsD) {
        varD = MIN(spdAccVar, ftype(sq(gpsHighG.lagErr.z)));
    }
"""
newblock = newblock.replace(body_old, body)
p = 'libraries/AP_NavEKF3/AP_NavEKF3_PosVelFusion.cpp'
s = open(p).read()
m2 = re.search(r'#if EK3_FEATURE_GPS_HIGH_G_DEWEIGHT\n/\*\n  update the velocity error.*?#endif // EK3_FEATURE_GPS_HIGH_G_DEWEIGHT\n', s, re.S)
s = s[:m2.start()] + newblock + s[m2.end():]
old_call = re.search(r'#if EK3_FEATURE_GPS_HIGH_G_DEWEIGHT\n        // after the aliasing check.*?#endif\n\n', s, re.S)
s = s[:old_call.start()] + s[old_call.end():]
o = "                imax = 1;\n            }\n\n            // Apply an innovation consistency threshold test"
assert s.count(o) == 1
s = s.replace(o, """                imax = 1;
            }
#if EK3_FEATURE_GPS_HIGH_G_DEWEIGHT
            if (!badIMUdata && (badIMUdata_ms != imuSampleTime_ms)) {
                ftype highGVarNE, highGVarD;
                getGpsHighGCheckVar(imax, highGVarNE, highGVarD);
                R_OBS_DATA_CHECKS[0] += highGVarNE;
                R_OBS_DATA_CHECKS[1] += highGVarNE;
                R_OBS_DATA_CHECKS[2] += highGVarD;
            }
#endif

            // Apply an innovation consistency threshold test""")
open(p, 'w').write(s)
h = 'libraries/AP_NavEKF3/AP_NavEKF3_core.h'
t = open(h).read()
t = t.replace("    void getGpsHighGCheckVar(ftype &varNE, ftype &varD) const;\n", "    void getGpsHighGCheckVar(uint8_t imax, ftype &varNE, ftype &varD) const;\n")
mc = re.search(r'    // EK3_OPTIONS GpsHighGDeweight: the time constant.*?static constexpr ftype GPS_HIGH_G_MIN_ERR_MPS = 1.0;\n', t, re.S)
t = t[:mc.start()] + t[mc.end():]
open(h, 'w').write(t)
print('ported', variant)
