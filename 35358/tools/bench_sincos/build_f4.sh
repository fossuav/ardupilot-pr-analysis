#!/bin/bash
# F4 (SpeedyBeeF405AIO) firmwares for the sincosf A/B, on #35358's base, each with the same bench-only RPM
# source (the Lua sweep in C++, as the board has no scripting) and idle-thread load statistics compiled in:
#   A  53859c1138 + RPM source              libm sinf() and cosf()
#   S  A + NotchFilter calling sincosf()
#   H  bd5a581d84 + RPM source              calculate_sinf_cosf()
#   M  1cfc2ea1, the 4.6.0-beta5 the board ran before, unchanged, for the restore
SP=/tmp/claude-1000/s/864656940489/scratchpad/sincos-ab
REPO=/home/andy/github/ardupilot-rp2350
WT=/home/andy/github/ardupilot-sincos-h7
OUT=$SP/fw
L=$SP/logs
B=SpeedyBeeF405AIO
F=libraries/Filter/NotchFilter.cpp
C=ArduCopter/Copter.cpp
GC=(-c user.name=bench -c user.email=bench@localhost)
cd "$WT" || exit 1
source <(sed -n '/^subs() {/,/^}/p;/^sincos_patch() {/,/^}/p' "$SP/build_all.sh")

rpm_patch() {
    python3 - "$C" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
old = "void Copter::rc_loop()\n{\n"
assert s.count(old) == 1
new = old + """    // bench only: the notch A/B's Lua RPM source, for a board without scripting
    static uint32_t bench_rpm_ms;
    const uint32_t bench_now_ms = AP_HAL::millis();
    if (bench_now_ms - bench_rpm_ms >= 12) {
        bench_rpm_ms = bench_now_ms;
        static const float bench_offset_hz[4] {0.0f, 3.1f, -4.2f, 5.3f};
        const float bench_hz = 224.0f + 60.0f * sinf(2.0f * M_PI * bench_now_ms * 0.001f / 8.0f);
        for (uint8_t i = 0; i < 4; i++) {
            AP::esc_telem().update_rpm(i, (bench_hz + bench_offset_hz[i]) * 60.0f, 0.0f);
        }
    }
"""
s = s.replace(old, new)
inc = '#include "version.h"\n'
assert s.count(inc) == 1
s = s.replace(inc, inc + "#include <AP_ESC_Telem/AP_ESC_Telem.h>\n")
open(p, "w").write(s)
PY
}

build() {
    local tag=$1
    mkdir -p "$OUT/$B/$tag"
    if ./waf copter > "$L/${B}_$tag.log" 2>&1; then
        cp build/$B/bin/arducopter "$OUT/$B/$tag/arducopter.elf"
        cp build/$B/bin/arducopter.apj "$OUT/$B/$tag/arducopter.apj"
        echo "  $B $tag $(git rev-parse --short=10 HEAD), warnings $(grep -c 'warning:' "$L/${B}_$tag.log"), $(grep -E 'bin/arducopter +[0-9]+' "$L/${B}_$tag.log" | tr -s ' ' | cut -d' ' -f2-6 | sed -n '$p')"
    else
        echo "  $B $tag build FAILED, see $L/${B}_$tag.log"; exit 1
    fi
}

git checkout -q --detach 53859c1138 || exit 1
subs
./waf configure --board $B --define AP_CPU_IDLE_STATS_ENABLED=1 > "$L/f4_configure.log" 2>&1 || { echo "F4 configure failed"; exit 1; }
rpm_patch || exit 1
git add "$C"
git "${GC[@]}" commit -q -m "bench only: RPM source for the notch A/B" || exit 1
RPM=$(git rev-parse HEAD)
build A
sincos_patch || exit 1
git add "$F"
git "${GC[@]}" commit -q -m "bench only: notch calls sincosf()" || exit 1
build S
git checkout -q --detach bd5a581d84 || exit 1
git "${GC[@]}" cherry-pick "$RPM" > /dev/null || exit 1
build H
git checkout -q --detach 1cfc2ea1 || exit 1
subs
./waf configure --board $B > "$L/f4_configure_m.log" 2>&1 || { echo "F4 configure (M) failed"; exit 1; }
build M
for t in A S H; do
    e=$OUT/$B/$t/arducopter.elf
    sym=$(arm-none-eabi-nm -C "$e" | grep -m1 'NotchFilter<Vector3<float> >::init_with_A_and_Q' | awk '{print $1}')
    echo "  $t init calls: $(arm-none-eabi-objdump -d --no-show-raw-insn --start-address=0x$sym --stop-address=$(printf '0x%x' $((0x$sym + 600))) "$e" | grep -E '\sbl?\s' | grep -oE '<(sinf|cosf|sincosf|_ZL19calculate_sinf_cosffRfS_)>' | sort | uniq -c | tr -s ' ' | tr '\n' ';'), idle stats: $(strings -a "$e" | grep -c ThreadsV3)"
done
echo "build_f4 done"
