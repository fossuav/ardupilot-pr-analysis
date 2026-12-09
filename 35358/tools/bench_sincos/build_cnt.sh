#!/bin/bash
# Counting builds: sinf()/cosf() calls by caller, reported in @SYS/threads.txt
SP=/tmp/claude-1000/s/864656940489/scratchpad/sincos-ab
L=$SP/logs
GC=(-c user.name=bench -c user.email=bench@localhost)
out() {
    local b=$1 tag=$2
    mkdir -p "$SP/fw/$b/$tag"
    cp build/$b/bin/arducopter "$SP/fw/$b/$tag/arducopter.elf"
    cp build/$b/bin/arducopter.apj "$SP/fw/$b/$tag/arducopter.apj"
    echo "  $b $tag $(git rev-parse --short=10 HEAD) warnings $(grep -c 'warning:' "$L/cnt_$b.log"), hash $(strings -a build/$b/bin/arducopter | grep -m1 -oE 'V4\.8\.0-[a-z0-9-]+ \([0-9a-f]{8}\)'), wraps $(arm-none-eabi-nm build/$b/bin/arducopter | grep -c -E ' T __wrap_(sinf|cosf)$')"
}
cd /home/andy/github/ardupilot-sincos-h7 || exit 1
git checkout -q --detach 86aacd3b7f && python3 $SP/cnt_patch.py && git add -A libraries/AP_HAL_ChibiOS/BenchTrigCount.cpp libraries/AP_HAL_ChibiOS/Util.cpp Tools/ardupilotwaf/chibios.py && git "${GC[@]}" commit -q -m "bench only: count sinf/cosf calls by caller" || exit 1
CNT=$(git rev-parse HEAD)
./waf configure --board TBS_LUCID_H7 > $L/cnt_TBS_LUCID_H7_configure.log 2>&1 && ./waf copter > $L/cnt_TBS_LUCID_H7.log 2>&1 && out TBS_LUCID_H7 C || { echo "H7 build failed"; grep -m3 error $L/cnt_TBS_LUCID_H7.log; exit 1; }
git "${GC[@]}" cherry-pick 811eb54ef8 > /dev/null || { echo "RPM cherry-pick failed"; exit 1; }
./waf configure --board SpeedyBeeF405AIO --define AP_CPU_IDLE_STATS_ENABLED=1 > $L/cnt_SpeedyBeeF405AIO_configure.log 2>&1 && ./waf copter > $L/cnt_SpeedyBeeF405AIO.log 2>&1 && out SpeedyBeeF405AIO C || { echo "F4 build failed"; grep -m3 error $L/cnt_SpeedyBeeF405AIO.log; exit 1; }
git checkout -q pr-notch-sinf-cosf-wide
cd /home/andy/github/ardupilot-sincos-rp || exit 1
git checkout -q --detach 7239862e92 && python3 $SP/cnt_patch.py && git add -A libraries/AP_HAL_ChibiOS/BenchTrigCount.cpp libraries/AP_HAL_ChibiOS/Util.cpp Tools/ardupilotwaf/chibios.py && git "${GC[@]}" commit -q -m "bench only: count sinf/cosf calls by caller" || exit 1
./waf configure --board RPI_UAVFC > $L/cnt_RPI_UAVFC_configure.log 2>&1 && ./waf copter > $L/cnt_RPI_UAVFC.log 2>&1 && out RPI_UAVFC C || { echo "RP build failed"; grep -m3 -E 'error|no symbol' $L/cnt_RPI_UAVFC.log; exit 1; }
echo "build_cnt done"
