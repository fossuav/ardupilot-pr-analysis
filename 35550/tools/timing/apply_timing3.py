# TEMPORARY bench instrumentation: DWT cycles for CovariancePrediction and for the block this change replaces
import sys
path = sys.argv[1] + '/libraries/AP_NavEKF3/AP_NavEKF3_core.cpp'
s = open(path).read()
anchor = '#define P (const_cast<const Matrix24 &>(Pmut))\n'
assert s.count(anchor) == 1
s = s.replace(anchor, anchor + '''
// TEMPORARY: bench timing of CovariancePrediction, not for merge
#include <hal.h>
static uint32_t cp_total_cyc, cp_block_cyc, cp_calls, cp_report_ms;
static inline uint32_t cp_cyc() { return DWT->CYCCNT; }
static void cp_timing(uint8_t core_index, uint32_t total_cyc, unsigned lim)
{
    if (core_index != 0) {
        return;
    }
    cp_total_cyc += total_cyc;
    cp_calls++;
    const uint32_t now_ms = AP_HAL::millis();
    if (now_ms - cp_report_ms >= 10000) {
        GCS_SEND_TEXT(MAV_SEVERITY_INFO, "CP total %u block %u cyc (%u calls) lim %u",
                      unsigned(cp_total_cyc / cp_calls), unsigned(cp_block_cyc / cp_calls), unsigned(cp_calls), lim);
        cp_total_cyc = cp_block_cyc = cp_calls = 0;
        cp_report_ms = now_ms;
    }
}
''')
call = '        CovariancePrediction(nullptr);\n'
assert s.count(call) == 1
s = s.replace(call, '''        CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
        DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
        // interrupts held off so the count is the code's own, not preemption
        chSysLock();
        const uint32_t cp_t0 = cp_cyc();
        CovariancePrediction(nullptr);
        const uint32_t cp_dt = cp_cyc() - cp_t0;
        chSysUnlock();
        cp_timing(core_index, cp_dt, stateIndexLim);
''')
end = '    // add the general state process noise variances\n'
assert s.count(end) == 1
s = s.replace(end, '    if (core_index == 0) {\n        cp_block_cyc += cp_cyc() - cp_blk0;\n    }\n' + end)
for start in ('    // we calculate the lower diagonal and copy to take advantage of symmetry\n\n#if EKF3_COVPRED_BYTECODE\n', '    // intermediate calculations\n',
              '    // calculate the predicted covariance due to inertial sensor error propagation\n    EKF3_predict_covariance('):
    if s.count(start) == 1:
        s = s.replace(start, '    const uint32_t cp_blk0 = cp_cyc();\n' + start)
        break
else:
    sys.exit('no block start')
open(path, 'w').write(s)
print('instrumented', path)
