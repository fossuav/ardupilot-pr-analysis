#!/bin/bash
# Build the sincosf A/B firmwares.
#   H7 (TBS_LUCID_H7), on #35358's base:
#     A  53859c1138  PR base + its test commit, libm sinf() and cosf()
#     S  A + NotchFilter calling sincosf()
#     H  bd5a581d84  PR head, calculate_sinf_cosf()
#     M  e87d40e0    upstream master the board ran before, for the restore
#   RP2350 (RPI_UAVFC), on alpha2 7239862e92:
#     H  alpha2 as is (carries the helper and its SRAM line)
#     A  helper and its SRAM line reverted
#     S  A + sincosf(), with newlib's wf_sincos.o in SRAM beside sinf and cosf
SP=/tmp/claude-1000/s/864656940489/scratchpad/sincos-ab
REPO=/home/andy/github/ardupilot-rp2350
WT_H7=/home/andy/github/ardupilot-sincos-h7
WT_RP=/home/andy/github/ardupilot-sincos-rp
OUT=$SP/fw
L=$SP/logs
F=libraries/Filter/NotchFilter.cpp
REG=libraries/AP_HAL_ChibiOS/rp2350/rp2350_ramfunc2_registry.txt
mkdir -p "$OUT" "$L"
GC=(-c user.name=bench -c user.email=bench@localhost)

subs() {
    for p in $(git config -f .gitmodules --get-regexp 'submodule\..*\.path' | awk '{print $2}'); do
        if [ -e "$REPO/$p/.git" ] && [ "$p" != "modules/ChibiOS" ]; then
            git submodule update --init --reference "$REPO/$p" -- "$p" > /dev/null 2>&1 || git submodule update --init -- "$p" > /dev/null 2>&1
        fi
    done
    local pin
    pin=$(git ls-tree HEAD modules/ChibiOS | awk '{print $3}')
    git submodule update --init --reference "$REPO/modules/ChibiOS" -- modules/ChibiOS > /dev/null 2>&1
    if [ "$(git -C modules/ChibiOS rev-parse HEAD 2>/dev/null)" != "$pin" ]; then
        git -C modules/ChibiOS fetch -q https://github.com/ArduPilot/ChibiOS.git "$pin" \
            && git -C modules/ChibiOS checkout -q --detach "$pin" || { echo "ChibiOS pin failed"; exit 1; }
    fi
    echo "  ChibiOS at $(git -C modules/ChibiOS rev-parse --short=10 HEAD), pin $(echo "$pin" | cut -c1-10)"
}

sincos_patch() {
    python3 - "$F" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
old_a = "        float alpha = sinf(omega) / (2 * Q);\n"
old_b = "        b1 = -2.0 * cosf(omega);\n"
assert s.count(old_a) == 1 and s.count(old_b) == 1, "notch code not as expected"
s = s.replace(old_a, "        float sin_omega, cos_omega;\n        sincosf(omega, &sin_omega, &cos_omega);\n"
                     "        float alpha = sin_omega / (2 * Q);\n")
s = s.replace(old_b, "        b1 = -2.0 * cos_omega;\n")
open(p, "w").write(s)
PY
}

build() {
    local board=$1 tag=$2
    mkdir -p "$OUT/$board/$tag"
    if ./waf copter > "$L/${board}_$tag.log" 2>&1; then
        cp build/"$board"/bin/arducopter "$OUT/$board/$tag/arducopter.elf"
        cp build/"$board"/bin/arducopter.apj "$OUT/$board/$tag/arducopter.apj"
        echo "  $board $tag $(git rev-parse --short=10 HEAD), warnings $(grep -c 'warning:' "$L/${board}_$tag.log"), $(grep -E 'bin/arducopter +[0-9]+' "$L/${board}_$tag.log" | tr -s ' ' | cut -d' ' -f2-5 | sed -n '$p')"
    else
        echo "  $board $tag build FAILED, see $L/${board}_$tag.log"; exit 1
    fi
}

trig_calls() {
    local e=$1
    arm-none-eabi-objdump -dC "$e" | awk '/^[0-9a-f]+ <NotchFilter<Vector3<float> >::init_with_A_and_Q/,/^$/' \
        | grep -oE 'bl?x? +[0-9a-f]+ <[^>]+>' | grep -oE '<[^>]+>' | sort | uniq -c | tr '\n' ' '
}

echo "=== RP2350 worktree on alpha2"
[ -d "$WT_RP" ] || git -C "$REPO" worktree add -q --detach "$WT_RP" 7239862e92 || exit 1
cd "$WT_RP" || exit 1
subs
./waf configure --board RPI_UAVFC > "$L/rp_configure.log" 2>&1 || { echo "RP configure failed"; exit 1; }
git checkout -q --detach 7239862e92
build RPI_UAVFC H
git revert --no-commit 258a9d97c0 1b20da9556 > /dev/null || exit 1
git "${GC[@]}" commit -q -m "bench only: notch back to libm sinf() and cosf()" || exit 1
build RPI_UAVFC A
sincos_patch || exit 1
sed -i 's#^(archive)|lib_a-sf_cos.o.*#&\n(archive)|lib_a-wf_sincos.o  \# sincosf wrapper, bench only#' "$REG"
grep -q 'lib_a-wf_sincos.o' "$REG" || { echo "registry line not added"; exit 1; }
git add "$F" "$REG"
git "${GC[@]}" commit -q -m "bench only: notch calls sincosf()" || exit 1
build RPI_UAVFC S
for t in A S H; do echo "  RP $t: $(trig_calls "$OUT/RPI_UAVFC/$t/arducopter.elf")"; done

echo "=== H7 worktree on #35358's base"
[ -d "$WT_H7" ] || git -C "$REPO" worktree add -q --detach "$WT_H7" 53859c1138 || exit 1
cd "$WT_H7" || exit 1
git checkout -q --detach 53859c1138
subs
./waf configure --board TBS_LUCID_H7 > "$L/h7_configure.log" 2>&1 || { echo "H7 configure failed"; exit 1; }
build TBS_LUCID_H7 A
sincos_patch || exit 1
git add "$F"
git "${GC[@]}" commit -q -m "bench only: notch calls sincosf()" || exit 1
build TBS_LUCID_H7 S
git checkout -q --detach bd5a581d84
build TBS_LUCID_H7 H
for t in A S H; do echo "  H7 $t: $(trig_calls "$OUT/TBS_LUCID_H7/$t/arducopter.elf")"; done
git checkout -q --detach e87d40e0
subs
./waf configure --board TBS_LUCID_H7 > "$L/h7_configure_m.log" 2>&1 || { echo "H7 configure (M) failed"; exit 1; }
build TBS_LUCID_H7 M
echo "build_all done"
