"""Test only. Run in a checkout of master d3f00198f6: adds a build that swaps the old and
new gyro signalling every 2 s and times delay(). Then run instr_restamp.py, and configure
with --enable-stats."""
f="libraries/AP_InertialSensor/FastRateBuffer.cpp"; s=open(f).read()
def r(a,b):
    global s; assert s.count(a)==1,a; s=s.replace(a,b)
r("// enable the fast rate buffer and start",'''// ---- test only ----
#include <ch.h>
#include <GCS_MAVLink/GCS.h>
extern volatile uint32_t ab_delay_passes;
struct ABWin { uint32_t n, wokenn, sum, max, ctx, us; uint8_t mode; };
static volatile uint32_t ab_t0; static uint32_t ab_ctx0, ab_us0; static ABWin ab_cur, ab_done; static volatile bool ab_ready; static uint8_t ab_mode;
static void ab_sample()
{
    const uint32_t now = AP_HAL::micros();
    if (now - ab_us0 > 2000000U) {
        const uint32_t c = ch0.kernel_stats.n_ctxswc;
        ab_cur.ctx = c - ab_ctx0; ab_cur.us = now - ab_us0; ab_cur.mode = ab_mode;
        if (!ab_ready) { ab_done = ab_cur; ab_ready = true; }
        ab_cur = {}; ab_ctx0 = c; ab_us0 = now; ab_mode ^= 1;
    }
    ab_cur.n++;
}
static void __attribute__((noinline)) delay_old(uint16_t ms) { uint64_t start = AP_HAL::micros64(); while ((AP_HAL::micros64() - start)/1000 < ms) { hal.scheduler->delay_microseconds(1000); } }
static void __attribute__((noinline)) delay_new(uint16_t ms) { const uint32_t start_us = AP_HAL::micros(); const uint32_t delay_us = ms * 1000U; while (AP_HAL::micros() - start_us < delay_us) { hal.scheduler->delay_microseconds(1000); } }
static bool __attribute__((noinline)) cond_old(uint64_t start, uint16_t ms) { return (AP_HAL::micros64() - start)/1000 < ms; }
static bool __attribute__((noinline)) cond_new(uint32_t start, uint32_t d) { return AP_HAL::micros() - start < d; }
class ABT { public: void run() {
    uint8_t k = 0; uint32_t p0 = ab_delay_passes, t0 = AP_HAL::millis();
    static const uint16_t MS[] {1, 2, 5, 20, 100, 500};
    while (true) {
        hal.scheduler->delay(500);
        if (ab_ready) { const ABWin w = ab_done; ab_ready = false;
            GCS_SEND_TEXT(MAV_SEVERITY_INFO, "I%u %lu %lu %lu %lu %lu %lu", w.mode, (unsigned long)w.n, (unsigned long)w.wokenn, (unsigned long)w.sum, (unsigned long)w.max, (unsigned long)w.ctx, (unsigned long)w.us); }
        if (++k % 4 == 0) {
            const uint16_t ms = MS[(k/4) % 6]; uint32_t so = 0, sn = 0; const uint8_t N = ms >= 100 ? 1 : 10;
            for (uint8_t i=0; i<N; i++) { uint32_t a = AP_HAL::micros(); delay_old(ms); uint32_t b = AP_HAL::micros(); delay_new(ms); so += b - a; sn += AP_HAL::micros() - b; }
            uint32_t mo = UINT32_MAX, mn = UINT32_MAX; const uint64_t s64 = AP_HAL::micros64();
            for (uint16_t i=0; i<300; i++) { uint32_t a = DWT->CYCCNT; cond_old(s64, 60000); uint32_t b = DWT->CYCCNT; cond_new((uint32_t)s64, 60000000U); uint32_t c = DWT->CYCCNT; mo = MIN(mo, b-a); mn = MIN(mn, c-b); }
            const uint32_t t1 = AP_HAL::millis(), p1 = ab_delay_passes;
            GCS_SEND_TEXT(MAV_SEVERITY_INFO, "D %u %lu %lu cyc %lu %lu pass/s %lu", ms, (unsigned long)so/N, (unsigned long)sn/N, (unsigned long)mo, (unsigned long)mn, (unsigned long)((p1-p0)*1000U/(t1-t0)));
            p0 = p1; t0 = t1;
        }
    } } };
static ABT abt; static bool ab_started;

// enable the fast rate buffer and start''')
r("    fast_rate_buffer_enabled = fast_rate_buffer != nullptr;\n",'''    fast_rate_buffer_enabled = fast_rate_buffer != nullptr;
    if (!ab_started) { ab_started = true; hal.scheduler->thread_create(FUNCTOR_BIND(&abt, &ABT::run, void), "ABT", 3000, AP_HAL::Scheduler::PRIORITY_IO, 0); }
''')
r("    if (_rate_loop_gyro_window.available() == 0) {\n        _notifier.wait_blocking();\n    }\n\n    WITH_SEMAPHORE(_mutex);\n\n    return _rate_loop_gyro_window.pop(gyro);",'''    bool woke = false;
    if (_rate_loop_gyro_window.available() == 0) {
        _notifier.wait_blocking(); woke = true;
    }

    WITH_SEMAPHORE(_mutex);

    const bool ret = _rate_loop_gyro_window.pop(gyro);
    if (woke && ret) { const uint32_t d = DWT->CYCCNT - ab_t0; ab_cur.wokenn++; ab_cur.sum += d; ab_cur.max = MAX(ab_cur.max, d); }
    return ret;''')
r('''    WITH_SEMAPHORE(fast_rate_buffer->_mutex);

    if (!fast_rate_buffer->_rate_loop_gyro_window.push(gyro)) {
        debug("dropped rate loop sample");
    }
    fast_rate_buffer->rate_decimation_count = 0;
    fast_rate_buffer->_notifier.signal();
''','''    ab_sample();
    if (ab_mode == 0) {
        WITH_SEMAPHORE(fast_rate_buffer->_mutex);

        if (!fast_rate_buffer->_rate_loop_gyro_window.push(gyro)) {
            debug("dropped rate loop sample");
        }
        fast_rate_buffer->rate_decimation_count = 0;
        ab_t0 = DWT->CYCCNT;
        fast_rate_buffer->_notifier.signal();
        return true;
    }
    {
        WITH_SEMAPHORE(fast_rate_buffer->_mutex);

        if (!fast_rate_buffer->_rate_loop_gyro_window.push(gyro)) {
            debug("dropped rate loop sample");
        }
        fast_rate_buffer->rate_decimation_count = 0;
    }
    ab_t0 = DWT->CYCCNT;
    fast_rate_buffer->_notifier.signal();
''')
open(f,"w").write(s)
f="libraries/AP_HAL_ChibiOS/Scheduler.cpp"; s=open(f).read()
r("void Scheduler::delay(uint16_t ms)\n{","volatile uint32_t ab_delay_passes; // test only\nvoid Scheduler::delay(uint16_t ms)\n{")
r("start)/1000 < ms) {\n","start)/1000 < ms) {\n        ab_delay_passes++;\n"); open(f,"w").write(s)
