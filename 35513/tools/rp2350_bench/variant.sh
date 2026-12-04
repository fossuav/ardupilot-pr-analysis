#!/bin/bash
# upload one firmware, bring the bridge up, time 3 builds at 120 KB, bisect the build heap
set -u
apj=$1; tag=$2; setup=${3:-}
T=/home/andy/github/ardupilot-pr-analysis/35513/tools/rp2350_bench
S=/tmp/claude-1000/s/512742464708/scratchpad
PY=~/venv-ardupilot/bin/python
PROG=$S/lp70/large_program.lua
$T/stop_bridge.sh COM15 >/dev/null
cd /home/andy/github/rp2350-lua-image
timeout 180 python.exe "$(wslpath -w Tools/scripts/uploader.py)" --port COM15 "$(wslpath -w $apj)" > $S/upload-$tag.log 2>&1
grep -a -q "Rebooting" $S/upload-$tag.log || { echo "UPLOAD FAILED"; exit 1; }
cd $T
nohup python.exe "$(wslpath -w $T/bridge.py)" COM15 127.0.0.1 5770 > $S/bridge-$tag.log 2>&1 &
sleep 10
if [ -n "$setup" ]; then
  timeout 120 $PY - <<'PYEOF'
from mav import connect
from pymavlink.mavftp import MAVFTP
m = connect(); f = MAVFTP(m, m.target_system, m.target_component)
f.cmd_rename(["/APM/scripts/LED_roll.lua", "/APM/LED_roll.lua.aside"]); f.process_ftp_reply("Rename", timeout=10)
f.cmd_list(["/APM/scripts"]); f.process_ftp_reply("ListDirectory", timeout=10)
print("scripts:", [e.name for e in f.list_result or []])
PYEOF
  timeout 60 $PY mav.py set SCR_ENABLE=1 SCR_DEBUG_OPTS=64 SCR_HEAP_SIZE=122880 | tail -3
  timeout 30 $PY mav.py reboot | tail -1
  sleep 15
fi
echo "== $tag build time at 120 KB"
timeout 400 $PY build_time.py $PROG 3 120
echo "== $tag build heap"
timeout 1500 $PY heap_needed.py $PROG 30 80 rebuild
