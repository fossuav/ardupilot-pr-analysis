def edit(path, old, new, count=1):
    s = open(path).read()
    assert s.count(old) == count, (path, old[:70], s.count(old))
    open(path, 'w').write(s.replace(old, new))
h = 'libraries/AP_NavEKF3/AP_NavEKF3.h'
edit(h, """        GpsHighGDeweight        = (1<<8),  // Deweight GPS velocity by the velocity change over a lagging receiver's lag
""", """        GpsHighGDeweight        = (1<<8),  // Deweight GPS velocity by the velocity change over a lagging receiver's lag
        GpsSpdAccCheck          = (1<<9),  // EXPERIMENT: widen the GPS velocity check by the reported speed accuracy while manoeuvring
        GpsSpdAccCheckAlways    = (1<<10), // EXPERIMENT: the same, always
""")
c = 'libraries/AP_NavEKF3/AP_NavEKF3_core.h'
edit(c, """    void getGpsHighGObsVar(ftype &varNE, ftype &varD) const;
""", """    void getGpsHighGObsVar(ftype &varNE, ftype &varD) const;
    // EXPERIMENT: the speed accuracy variances added to this step's GPS velocity check
    void getGpsSpdAccCheckVar(ftype &varNE, ftype &varD) const;
    // EXPERIMENT: true if the velocity check this step tests every axis on the GPS's observation
    bool gpsVelCheckAxesAreGps() const;
""")
p = 'libraries/AP_NavEKF3/AP_NavEKF3_PosVelFusion.cpp'
edit(p, """    if (!frontend->option_is_enabled(NavEKF3::Option::GpsHighGDeweight)) {
        gpsHighG.lagErr.zero();
        gpsHighG.lastAccelClip_ms = 0;
        return;
    }
    const float leak""", """    if (!frontend->option_is_enabled(NavEKF3::Option::GpsHighGDeweight) &&
        !frontend->option_is_enabled(NavEKF3::Option::GpsSpdAccCheck)) {
        gpsHighG.lagErr.zero();
        gpsHighG.lastAccelClip_ms = 0;
        return;
    }
    const float leak""")
edit(p, """void NavEKF3_core::getGpsHighGObsVar(ftype &varNE, ftype &varD) const
{
    varNE = 0;
    varD = 0;
    // the GPS velocity is loaded only when aiding is absolute
    if (!gpsHighG.velObsNE || fusingStationaryZeroVel) {
        return;
    }
    bool velZTested = frontend->sources.useVelZSource(AP_NavEKF_Source::SourceZ::GPS, core_index) && gpsDataDelayed.have_vz;
#if EK3_FEATURE_EXTERNAL_NAV
    velZTested = velZTested || (frontend->sources.useVelZSource(AP_NavEKF_Source::SourceZ::EXTNAV, core_index) && useExtNavVel);
#endif
    if (velZTested && !(gpsHighG.velObsD && gpsDataDelayed.have_vz)) {
        return;
    }
""", """bool NavEKF3_core::gpsVelCheckAxesAreGps() const
{
    // the GPS velocity is loaded only when aiding is absolute
    if (!gpsHighG.velObsNE || fusingStationaryZeroVel) {
        return false;
    }
    bool velZTested = frontend->sources.useVelZSource(AP_NavEKF_Source::SourceZ::GPS, core_index) && gpsDataDelayed.have_vz;
#if EK3_FEATURE_EXTERNAL_NAV
    velZTested = velZTested || (frontend->sources.useVelZSource(AP_NavEKF_Source::SourceZ::EXTNAV, core_index) && useExtNavVel);
#endif
    return !(velZTested && !(gpsHighG.velObsD && gpsDataDelayed.have_vz));
}

void NavEKF3_core::getGpsSpdAccCheckVar(ftype &varNE, ftype &varD) const
{
    static constexpr ftype GPS_HIGH_G_MIN_ERR_MPS = 1.0;
    varNE = 0;
    varD = 0;
    if (!(gpsSpdAccuracy > 0) || !gpsVelCheckAxesAreGps()) {
        return;
    }
    bool add = frontend->option_is_enabled(NavEKF3::Option::GpsSpdAccCheckAlways);
    if (!add && frontend->option_is_enabled(NavEKF3::Option::GpsSpdAccCheck)) {
        const bool clipHold = (gpsHighG.lastAccelClip_ms != 0) && (int32_t(imuDataDelayed.time_ms - gpsHighG.lastAccelClip_ms) < GPS_HIGH_G_CLIP_HOLD_MS);
        const bool imuManoeuvre = (gpsHighG.lagErr.xy().length() > GPS_HIGH_G_MIN_ERR_MPS) || (fabsF(gpsHighG.lagErr.z) > GPS_HIGH_G_MIN_ERR_MPS);
        add = imuManoeuvre && !clipHold && !badIMUdata;
    }
    if (!add) {
        return;
    }
    const ftype var = sq(constrain_ftype(gpsSpdAccuracy, 0, 50.0f));
    varNE = var;
    if (gpsHighG.velObsD) {
        varD = var;
    }
}

void NavEKF3_core::getGpsHighGObsVar(ftype &varNE, ftype &varD) const
{
    varNE = 0;
    varD = 0;
    if (!gpsVelCheckAxesAreGps()) {
        return;
    }
""")
edit(p, """            R_OBS_DATA_CHECKS[0] += highGVarNE;
            R_OBS_DATA_CHECKS[1] += highGVarNE;
            R_OBS_DATA_CHECKS[2] += highGVarD;
        }
#endif
""", """            R_OBS_DATA_CHECKS[0] += highGVarNE;
            R_OBS_DATA_CHECKS[1] += highGVarNE;
            R_OBS_DATA_CHECKS[2] += highGVarD;
        }
        if (!badIMUdata && (badIMUdata_ms != imuSampleTime_ms)) {
            ftype saccVarNE, saccVarD;
            getGpsSpdAccCheckVar(saccVarNE, saccVarD);
            R_OBS_DATA_CHECKS[0] += saccVarNE;
            R_OBS_DATA_CHECKS[1] += saccVarNE;
            R_OBS_DATA_CHECKS[2] += saccVarD;
        }
#endif
""")
print('experiment applied')
