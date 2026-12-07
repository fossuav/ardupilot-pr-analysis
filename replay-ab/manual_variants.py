#!/usr/bin/env python3
'''Hand-made reverts of beta commits whose git revert conflicts at the tip.
Applies one variant to a worktree's EKF3 source.

usage: manual_variants.py WORKTREE VARIANT
'''
import sys

wt, variant = sys.argv[1], sys.argv[2]
OF = wt + '/libraries/AP_NavEKF3/AP_NavEKF3_OptFlowFusion.cpp'
ME = wt + '/libraries/AP_NavEKF3/AP_NavEKF3_Measurements.cpp'


def edit(path, old, new):
    s = open(path).read()
    if s.count(old) != 1:
        raise SystemExit("%s: expected one match in %s" % (variant, path))
    open(path, 'w').write(s.replace(old, new))


SPELL = '''    if (really_fuse && (fabsF(ofDataDelayed.flowRadXY.x) < frontend->_maxFlowRate) &&
        (fabsF(ofDataDelayed.flowRadXY.y) < frontend->_maxFlowRate)) {
        if ((imuSampleTime_ms - flowTestTime_ms) > FLOW_AXIS_LOCKOUT_MS / 2) {
            flowFuseTimeAxis_ms[0] = flowFuseTimeAxis_ms[1] = imuSampleTime_ms;
        }
        flowTestTime_ms = imuSampleTime_ms;
    }
'''

if variant == 'zrate':
    # ee93d2e594 (#35308): Z body rate from delAngBodyOF, as before
    edit(ME, '''        ofDataNew.bodyRadXYZ.z = bodyRateZ;
''', '''        (void)bodyRateZ;
        if (delTimeOF > 0.001f) {
            ofDataNew.bodyRadXYZ.z = delAngBodyOF.z / delTimeOF;
        } else if (imuDataNew.delAngDT > 0.001f){
            ofDataNew.bodyRadXYZ.z = imuDataNew.delAng.z / imuDataNew.delAngDT;
        } else {
            ofDataNew.bodyRadXYZ.z =  0.0f;
        }
''')
elif variant == 'noavg':
    # e9ceac93ec (#35308): the latest usable flow sample rather than the average (Z rate left averaged)
    edit(ME, '''    const bool haveUsableSample = (flowSampleCount > 0);
    if (haveUsableSample) {
        flowRates = flowRatesSum / flowSampleCount;
        gyroRates = flowGyroRatesSum / flowSampleCount;
        bodyRateZ = flowBodyRateZSum / flowSampleCount;
        flowQuality = flowQualitySum / flowSampleCount;
    }''', '''    const bool haveUsableSample = (rawFlowQuality > 0) && (rawFlowRates.length() < 4.2f) && (rawGyroRates.length() < 4.2f);
    if (haveUsableSample) {
        flowRates = rawFlowRates;
        gyroRates = rawGyroRates;
        bodyRateZ = flowSampleCount > 0 ? flowBodyRateZSum / flowSampleCount : 0.0f;
        flowQuality = rawFlowQuality;
    }''')
elif variant == 'spell':
    # d72738f87b (#33484): only a dip below FLOW_ALT_MIN restarts the lockout timers, as c8a184b8c4 had it
    edit(OF, SPELL, '''    if (flowRngBelowAltMin) {
        flowFuseTimeAxis_ms[0] = flowFuseTimeAxis_ms[1] = imuSampleTime_ms;
    }
''')
elif variant == 'spell_and_dip':
    # d72738f87b and c8a184b8c4 (#33484): nothing restarts the lockout timers
    edit(OF, SPELL, '')
elif variant == 'newrange':
    # fe9edfec10 (#33484): a lockout reset needs only a recent AGL KF range fusion
    edit(OF, '''    if (((imuSampleTime_ms - resetHgt.rngTime_ms) >= FLOW_RESET_RANGE_MAX_AGE_MS) ||
        ((imuSampleTime_ms - rngNewReadingTime_ms) >= FLOW_RESET_RANGE_MAX_AGE_MS)) {''',
         '''    if ((imuSampleTime_ms - resetHgt.rngTime_ms) >= FLOW_RESET_RANGE_MAX_AGE_MS) {''')
elif variant == 'flatrng':
    # 893f15a029 (#33585): range finder height does not count as the ground measured
    edit(OF, '''    const bool rngHgtTaken = rangeDataToFuse && (activeHgtSource == AP_NavEKF_Source::SourceZ::RANGEFINDER) &&''',
         '''    const bool rngHgtTaken = false && rangeDataToFuse && (activeHgtSource == AP_NavEKF_Source::SourceZ::RANGEFINDER) &&''')
else:
    raise SystemExit("unknown variant " + variant)
print("applied", variant)
