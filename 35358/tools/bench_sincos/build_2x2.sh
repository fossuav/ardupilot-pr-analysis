#!/bin/bash
# The two missing corners of placement x range check, for TBS_LUCID_H7:
#   HR  bd5a581d84 (static helper in NotchFilter.cpp) plus the quiet range check and out-of-line fallback
#   N0  4d7342140a (sincosf_fast in AP_Math.cpp) without the range check
SP=/tmp/claude-1000/s/864656940489/scratchpad/sincos-ab
WT=/home/andy/github/ardupilot-sincos-h7
L=$SP/logs
B=TBS_LUCID_H7
GC=(-c user.name=bench -c user.email=bench@localhost)
cd "$WT" || exit 1
build() {
    local tag=$1
    mkdir -p "$SP/fw/$B/$tag"
    ./waf copter > "$L/2x2_$tag.log" 2>&1 || { echo "$tag build FAILED"; exit 1; }
    cp build/$B/bin/arducopter "$SP/fw/$B/$tag/arducopter.elf"
    cp build/$B/bin/arducopter.apj "$SP/fw/$B/$tag/arducopter.apj"
    echo "  $tag $(git rev-parse --short=10 HEAD) warnings $(grep -c 'warning:' "$L/2x2_$tag.log"), $(grep -E 'bin/arducopter +[0-9]+' "$L/2x2_$tag.log" | tr -s ' ' | cut -d' ' -f2-5 | sed -n '$p')"
}
git checkout -q --detach bd5a581d84 || exit 1
./waf configure --board $B > "$L/2x2_configure.log" 2>&1 || exit 1
python3 - libraries/Filter/NotchFilter.cpp <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
fn = "static void calculate_sinf_cosf(float angle_rad, float &sin_angle, float &cos_angle)\n{\n"
assert s.count(fn) == 1
s = s.replace(fn, """static NOINLINE void calculate_sinf_cosf_libm(float angle_rad, float &sin_angle, float &cos_angle)
{
    sin_angle = sinf(angle_rad);
    cos_angle = cosf(angle_rad);
}

""" + fn)
guard_anchor = "    const bool upper_quarter = angle_rad >= THREE_QUARTER_PI_RAD;\n"
assert s.count(guard_anchor) == 1
s = s.replace(guard_anchor, """    if (!(isgreaterequal(angle_rad, 0.0f) && islessequal(angle_rad, PI_HIGH_RAD))) {
        calculate_sinf_cosf_libm(angle_rad, sin_angle, cos_angle);
        return;
    }

""" + guard_anchor)
open(p, 'w').write(s)
PY
git add libraries/Filter/NotchFilter.cpp && git "${GC[@]}" commit -q -m "bench only: helper with the range check" || exit 1
build HR
git checkout -q --detach 4d7342140a || exit 1
python3 - libraries/AP_Math/AP_Math.cpp <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = """    if (!(isgreaterequal(angle_rad, 0.0f) && islessequal(angle_rad, PI_HIGH_RAD))) {
        sincosf_libm(angle_rad, sin_out, cos_out);
        return;
    }
"""
assert s.count(old) == 1
s = s.replace(old, "")
s = s.replace("static NOINLINE void sincosf_libm(", "static NOINLINE void __attribute__((unused)) sincosf_libm(")
open(p, 'w').write(s)
PY
git add libraries/AP_Math/AP_Math.cpp && git "${GC[@]}" commit -q -m "bench only: sincosf_fast without the range check" || exit 1
build N0
git checkout -q pr-notch-sinf-cosf-ap-math-r3
for t in H HR N0 N; do e=$SP/fw/$B/$t/arducopter.elf; printf "  %-3s " $t; arm-none-eabi-nm -S $e | awk '$4 ~ /calculate_sinf_cosf|sincosf_fast|sincosf_libm/ {printf "%s@%s %dB  ", $4, $1, strtonum("0x"$2)}'; echo; done
echo "build_2x2 done"
