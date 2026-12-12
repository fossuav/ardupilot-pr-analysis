#!/bin/bash
# Replay logs through two Replay binaries (two heads of the same branch) and
# compare the replayed EKF3 cores. Bit 4 of EK3_OPTIONS is added to the
# value each log flew with.
#
#   ab_heads.sh <replay-a> <replay-b> <workdir> <log.BIN>...
#
# Build each Replay with ./waf configure --board sitl && ./waf replay at the
# head in question; the binary is build/sitl/tool/Replay.
set -e
A=$1; B=$2; W=$3; shift 3
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$W"
for log in "$@"; do
    name=$(basename "$log" .BIN)
    opt=$(python3 -c "
from pymavlink import DFReader
r = DFReader.DFReader_binary('$log')
v = 0
while True:
    m = r.recv_match(type='PARM')
    if m is None:
        break
    if m.Name == 'EK3_OPTIONS':
        v = int(m.Value)
print(v | 16)")
    for side in a b; do
        bin=$A; [ $side = b ] && bin=$B
        rm -rf "$W/$name-$side"; mkdir -p "$W/$name-$side"
        (cd "$W/$name-$side" && "$bin" --param EK3_OPTIONS=$opt "$log" > replay.out 2>&1)
    done
    echo "$name (EK3_OPTIONS $opt): $(python3 "$HERE/cmp_replay.py" "$(ls "$W/$name-a"/logs/*.BIN | tail -n 1)" "$(ls "$W/$name-b"/logs/*.BIN | tail -n 1)" | tr '\n' ' ')"
done
