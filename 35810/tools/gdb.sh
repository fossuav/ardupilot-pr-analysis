#!/bin/bash
# gdb.sh elf "gdbcmd"...   starts openocd (retrying the attach), runs gdb batch, stops openocd
S=$(dirname $(readlink -f $0)); D=/opt/openocd-0.12.0+dev-x64-win
elf=$(readlink -f $1); shift; args=(); for c in "$@"; do args+=(-ex "$c"); done
cd $D
for try in 1 2 3; do
 : > $S/oocd.log
 ./openocd.exe -s "$(wslpath -w $D/scripts)" -f "$(wslpath -w $S/h5.cfg)" > $S/oocd.log 2>&1 &
 P=$!; ok=0
 for i in $(seq 24); do grep -aq 'Listening on port 50000' $S/oocd.log && { ok=1; break; }; kill -0 $P 2>/dev/null || break; sleep 0.25; done
 [ $ok = 1 ] && break; echo "attach try $try failed: $(tail -n 1 $S/oocd.log)"; kill $P 2>/dev/null; wait $P 2>/dev/null; sleep 1
done
[ $ok = 1 ] || exit 1
timeout ${T:-30} arm-none-eabi-gdb --nx -batch -ex "set confirm off" -ex "set tcp connect-timeout 5" -ex "set pagination off" -ex "target extended-remote 127.0.0.1:50000" "${args[@]}" -ex "monitor resume" -ex "monitor shutdown" $elf 2>&1
(echo shutdown; sleep 0.5) | timeout 3 nc 127.0.0.1 50002 >/dev/null 2>&1; wait $P
