#!/bin/bash
# flash the counting build, set the board up, run its sequence: board_cnt.sh KIND BOARD PORT SEQUENCE
S=/tmp/claude-1000/s/864656940489/scratchpad/sincos-ab
W=/mnt/c/Users/Andy/AppData/Local/Temp/sincos-ab
KIND=$1 BOARD=$2 PORT=$3 SEQ=$4
cd $S && python3 -u run_seq_cnt.py $KIND flash fw/$BOARD/C/arducopter.apj || exit 1
sleep 15
cd $W && BENCH_PORT=$PORT BENCH_KIND=$KIND BENCH_DIR="C:\\Users\\Andy\\AppData\\Local\\Temp\\sincos-ab\\$KIND" WSLENV=BENCH_PORT:BENCH_KIND:BENCH_DIR timeout 500 python.exe -u bench_session_cnt.py setup > $KIND/setup_cnt.out 2>&1
echo "setup exit $?"; tr -d '\r' < $KIND/setup_cnt.out | grep -v WARNING | tail -n 6
cd $S && python3 -u run_seq_cnt.py $KIND $SEQ
