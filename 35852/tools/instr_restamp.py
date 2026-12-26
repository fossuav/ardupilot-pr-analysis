"""Test only, on top of instr_gyro_delay.py: stamps each sample before the lock."""
f="libraries/AP_InertialSensor/FastRateBuffer.cpp"; s=open(f).read()
def r(a,b,n=1):
    global s; assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
# stamp before the lock, so no reader can see a sample ahead of its stamp; keep the old stamp too
r("    ab_sample();\n    if (ab_mode == 0) {","    ab_sample();\n    ab_t1 = DWT->CYCCNT;\n    if (ab_mode == 0) {")
r("static volatile uint32_t ab_t0;","static volatile uint32_t ab_t0, ab_t1;")
r("struct ABWin { uint32_t n,","struct ABWin { uint32_t empty, nowait, late, sum1, max1; uint32_t n,")
r("    bool woke = false;\n","    bool woke = false;\n")
r("    if (woke && ret) { const uint32_t d","    if (woke && !ret) { ab_cur.empty++; }\n    if (!woke) { ab_cur.nowait++; }\n    if (woke && ret) { const uint32_t e = DWT->CYCCNT - ab_t1; ab_cur.sum1 += e; ab_cur.max1 = MAX(ab_cur.max1, e); if (DWT->CYCCNT - ab_t0 > 50000) { ab_cur.late++; } }\n    if (woke && ret) { const uint32_t d")
r('"I%u %lu %lu %lu %lu %lu %lu", w.mode,','"J%u %lu %lu %lu %lu %lu %lu %lu", w.mode, (unsigned long)w.n, (unsigned long)w.wokenn, (unsigned long)w.sum1, (unsigned long)w.max1, (unsigned long)w.empty, (unsigned long)w.nowait, (unsigned long)w.late);\n            if (false) GCS_SEND_TEXT(MAV_SEVERITY_INFO, "I%u %lu %lu %lu %lu %lu %lu", w.mode,')
open(f,"w").write(s)
