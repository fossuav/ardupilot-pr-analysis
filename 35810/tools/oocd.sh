#!/bin/bash
# oocd.sh "cmd" "cmd"... one-shot
D=/opt/openocd-0.12.0+dev-x64-win; H=$(wslpath -w $(dirname $(readlink -f $0))/h5.cfg)
args=(); for c in "$@"; do args+=(-c "$c"); done
cd $D; exec timeout 60 ./openocd.exe -s "$(wslpath -w $D/scripts)" -f "$H" -c init "${args[@]}" -c shutdown 2>&1
