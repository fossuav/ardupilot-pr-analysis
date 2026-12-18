"""apply the forensic print patch to an EKF3 tree carrying #35637 and #35649 (run from the tree's root)"""
def edit(path, old, new, count=1):
    s = open(path).read()
    assert s.count(old) == count, (path, old[:60], s.count(old))
    open(path, 'w').write(s.replace(old, new))
h = 'libraries/AP_NavEKF3/AP_NavEKF3_core.h'
edit(h, "    } gpsHighG;\n", "    } gpsHighG;\n    // FORENSIC scratch: shadow lag estimate, clip time, IMU-only velocity\n    Vector3f dbgLagErr;\n    Vector3F dbgVimu;\n    uint32_t dbgLastClip_ms;\n    ftype dbgAddNE, dbgAddD;\n    bool dbgAddSkipped;\n")
m = 'libraries/AP_NavEKF3/AP_NavEKF3_Measurements.cpp'
edit(m, "        gpsHighG.lastAccelClip_ms = MAX(imuSampleTime_ms, 1U);\n", "        gpsHighG.lastAccelClip_ms = MAX(imuSampleTime_ms, 1U);\n        dbgLastClip_ms = MAX(imuSampleTime_ms, 1U);\n")
p = 'libraries/AP_NavEKF3/AP_NavEKF3_PosVelFusion.cpp'
edit(p, "#include <AP_DAL/AP_DAL.h>\n", "#include <AP_DAL/AP_DAL.h>\n#include <stdio.h>\n")
edit(p, """void NavEKF3_core::updateGpsHighGLagErr(const Vector3F &delVelNav)
{
""", """void NavEKF3_core::updateGpsHighGLagErr(const Vector3F &delVelNav)
{
    {
        const float dbgLeak = constrain_float(float(imuDataDelayed.delVelDT) / GPS_HIGH_G_LAG_S, 0.0f, 1.0f);
        dbgLagErr = dbgLagErr * (1.0f - dbgLeak) + delVelNav.tofloat();
        dbgVimu += delVelNav;
        ::printf("XIMU,%lu,%u,%.4f,%.4f,%.4f\\n", (unsigned long)imuDataDelayed.time_ms, (unsigned)core_index,
                 (double)dbgVimu.x, (double)dbgVimu.y, (double)dbgVimu.z);
    }
""")
edit(p, """        CalculateVelInnovationsAndVariances(gpsDataDelayed.vel, frontend->_gpsHorizVelNoise.get(), frontend->gpsNEVelVarAccScale, gpsVelInnov, gpsVelVarInnov);
""", """        CalculateVelInnovationsAndVariances(gpsDataDelayed.vel, frontend->_gpsHorizVelNoise.get(), frontend->gpsNEVelVarAccScale, gpsVelInnov, gpsVelVarInnov);
        ::printf("XGPS,%lu,%u,%.4f,%.4f,%.4f,%.3f,%u\\n", (unsigned long)gpsDataDelayed.time_ms, (unsigned)core_index,
                 (double)gpsDataDelayed.vel.x, (double)gpsDataDelayed.vel.y, (double)gpsDataDelayed.vel.z,
                 (double)gpsSpdAccuracy, unsigned(gpsDataDelayed.have_vz));
""")
edit(p, """        if (!badIMUdata && (badIMUdata_ms != imuSampleTime_ms)) {
            ftype highGVarNE, highGVarD;
            getGpsHighGObsVar(highGVarNE, highGVarD);
""", """        dbgAddNE = 0;
        dbgAddD = 0;
        dbgAddSkipped = true;
        if (!badIMUdata && (badIMUdata_ms != imuSampleTime_ms)) {
            ftype highGVarNE, highGVarD;
            getGpsHighGObsVar(highGVarNE, highGVarD);
            dbgAddNE = highGVarNE;
            dbgAddD = highGVarD;
            dbgAddSkipped = false;
""")
edit(p, """            velTestRatio = innovVelSumSq / (varVelSum * sq(MAX(0.01 * (ftype)frontend->_gpsVelInnovGate, 1.0)));
""", """            velTestRatio = innovVelSumSq / (varVelSum * sq(MAX(0.01 * (ftype)frontend->_gpsVelInnovGate, 1.0)));
            {
                const bool dbgClipHold = (dbgLastClip_ms != 0) && (int32_t(imuDataDelayed.time_ms - dbgLastClip_ms) < GPS_HIGH_G_CLIP_HOLD_MS);
                ::printf("XHGF,%llu,%u,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%u,%u,%u,%u,%u,%u,%lu\\n",
                         (unsigned long long)AP::dal().micros64(), (unsigned)core_index, (double)velTestRatio, (double)dbgAddNE, (double)dbgAddD,
                         (double)(stateStruct.velocity.x - velPosObs[0]), (double)(stateStruct.velocity.y - velPosObs[1]),
                         (double)(stateStruct.velocity.z - velPosObs[2]),
                         (double)dbgLagErr.xy().length(), (double)dbgLagErr.z, unsigned(badIMUdata), unsigned(dbgClipHold), unsigned(dbgAddSkipped),
                         unsigned(frontend->option_is_enabled(NavEKF3::Option::GpsHighGDeweight)),
                         unsigned(uint8_t(gpsHighG.velObsNE) | (uint8_t(gpsHighG.velObsD) << 1)), unsigned(imax),
                         (unsigned long)imuDataDelayed.time_ms);
            }
""")
c = 'libraries/AP_NavEKF3/AP_NavEKF3_core.cpp'
edit(c, "#include <AP_VisualOdom/AP_VisualOdom.h>\n", "#include <AP_VisualOdom/AP_VisualOdom.h>\n#include <stdio.h>\n")
edit(c, """        outputYawCorrectionSum = wrap_PI_exact(outputYawCorrectionSum + yawCorrection);
    }
""", """        outputYawCorrectionSum = wrap_PI_exact(outputYawCorrectionSum + yawCorrection);
    }
    ::printf("XYCS,%llu,%u,%.7f,%.7f\\n", (unsigned long long)AP::dal().micros64(), (unsigned)core_index,
             (double)outputYawCorrectionSum, (double)yawCorrection);
""")
print('patched')
