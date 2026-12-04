#!/bin/bash
# flash an apj to the RPI_UAVFC on COM15 and collect STATUSTEXT/MEMINFO for $2 s
H=${H:-$PWD/out}; APJ=$1; SECS=$2; TAG=$3; mkdir -p $H
TOOLS=$(cd "$(dirname "$0")" && pwd)
REPO=${REPO:-$HOME/github/ardupilot}  # any checkout with Tools/scripts/uploader.py
ps aux | grep -E 'bridge[.]py COM15' | grep -v grep | awk '{print $2}' | xargs -r kill; sleep 2
tasklist.exe | grep -qi openocd && { echo "openocd running, not flashing"; exit 1; }
cd $REPO
ok=0
for attempt in 1 2 3; do
  if timeout 240 python.exe "$(wslpath -w Tools/scripts/uploader.py)" --port COM15 "$(wslpath -w $APJ)" > $H/upload_$TAG.log 2>&1; then ok=1; break; fi
  echo "upload attempt $attempt failed"; sleep 3
done
[ $ok = 1 ] || { tr '\r' '\n' < $H/upload_$TAG.log | grep -v -E '^\s*$' | tail -n 5; exit 1; }
sleep 5
cd $TOOLS/../../../32995/tools/scripting_profile && (nohup python.exe "$(wslpath -w bridge.py)" COM15 127.0.0.1 5793 > $H/bridge.log 2>&1 &)
sleep 2
python3 -I $TOOLS/listen.py 5793 $SECS > $H/$TAG.txt
grep -E 'CP |ArduCopter|forced reset|MEMINFO' $H/$TAG.txt
