"""Bench only: count sinf() and cosf() calls by caller, reported in @SYS/threads.txt.

Run from the root of an ArduPilot tree. Adds libraries/AP_HAL_ChibiOS/BenchTrigCount.cpp, links with
--wrap for sinf and cosf, and has Util::thread_info() print and reset the counts at each read.
"""
import os

SRC = r'''/*
  bench only: count sinf() and cosf() calls by caller. Util::thread_info()
  prints the counts since the previous read into @SYS/threads.txt, and resets
  them. Counts from several threads can race, so they are approximate.
 */
#include <AP_HAL/AP_HAL.h>
#include <AP_Common/ExpandingString.h>
#include <stdint.h>

extern "C" {
float __real_sinf(float x);
float __real_cosf(float x);
float __wrap_sinf(float x);
float __wrap_cosf(float x);
}

void bench_trig_report(ExpandingString &str);

namespace {
struct TrigSite {
    uint32_t return_address;
    uint32_t calls;
};
constexpr uint32_t TRIG_SITES = 64;
TrigSite sinf_sites[TRIG_SITES];
TrigSite cosf_sites[TRIG_SITES];
volatile uint32_t trig_overflow;

void count_call(TrigSite *sites, uint32_t return_address)
{
    const uint32_t start = (return_address >> 1) & (TRIG_SITES - 1);
    for (uint32_t i = 0; i < TRIG_SITES; i++) {
        TrigSite &site = sites[(start + i) & (TRIG_SITES - 1)];
        if (site.return_address == return_address) {
            site.calls++;
            return;
        }
        if (site.return_address == 0) {
            site.return_address = return_address;
            site.calls = 1;
            return;
        }
    }
    trig_overflow = trig_overflow + 1;
}

void report_sites(ExpandingString &str, const char *name, TrigSite *sites)
{
    for (uint32_t i = 0; i < TRIG_SITES; i++) {
        if (sites[i].calls != 0) {
            str.printf("TRIG %s 0x%08x %u\n", name, unsigned(sites[i].return_address), unsigned(sites[i].calls));
            sites[i].calls = 0;
        }
    }
}
}

float __wrap_sinf(float x)
{
    count_call(sinf_sites, uint32_t(uintptr_t(__builtin_return_address(0))));
    return __real_sinf(x);
}

float __wrap_cosf(float x)
{
    count_call(cosf_sites, uint32_t(uintptr_t(__builtin_return_address(0))));
    return __real_cosf(x);
}

void bench_trig_report(ExpandingString &str)
{
    str.printf("TRIG counts since the last read; overflow %u\n", unsigned(trig_overflow));
    report_sites(str, "sinf", sinf_sites);
    report_sites(str, "cosf", cosf_sites);
}
'''


def edit(path, old, new):
    s = open(path).read()
    assert s.count(old) == 1, (path, old)
    open(path, 'w').write(s.replace(old, new))


open('libraries/AP_HAL_ChibiOS/BenchTrigCount.cpp', 'w').write(SRC)
edit('Tools/ardupilotwaf/chibios.py',
     "    for w in wraplist:\n        bld.env.LINKFLAGS += ['-Wl,--wrap,%s' % w]\n",
     "    for w in wraplist:\n        bld.env.LINKFLAGS += ['-Wl,--wrap,%s' % w]\n"
     "    # bench only: count sinf() and cosf() calls by caller\n"
     "    bld.env.LINKFLAGS += ['-Wl,--wrap,sinf', '-Wl,--wrap,cosf']\n")
edit('libraries/AP_HAL_ChibiOS/Util.cpp',
     "__RAMFUNC__ void Util::thread_info(ExpandingString &str)\n{\n",
     "void bench_trig_report(ExpandingString &str);\n\n"
     "__RAMFUNC__ void Util::thread_info(ExpandingString &str)\n{\n    bench_trig_report(str);\n")
print("counting patch applied in", os.getcwd())
