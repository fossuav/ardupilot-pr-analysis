#!/bin/bash
# esc.sh period|off : loop a synthetic ESC reply on the TIM1 pins (PE9,11,13,14)
S=$(dirname $(readlink -f $0))
if [ $1 = off ]; then $S/oocd.sh "mww 0x40000400 0" "mww 0x4000040C 0" "mww 0x400213E4 2" "mww 0x4202100C 0x14450000" | grep -a rror; exit; fi
W=$($S/oocd.sh "mdw 0x4202100C" | grep -a ^0x | cut -d' ' -f2); python3 $S/esc.py $1 $W $S/esc.bin 9 11 13 14; N=$(stat -c %s $S/esc.bin); I=$(wslpath -w $S)/esc.bin; I=${I//\\//}
$S/oocd.sh "mww 0x44020C9C [expr {[lindex [read_memory 0x44020C9C 32 1] 0] | 2}]" "mww 0x40000400 0" "mww 0x400213E4 2" \
 "load_image {$I} 0x20090000 bin" "mww 0x20098000 $N" "mww 0x20098004 0x20090000" "mww 0x20098008 0x30018000" \
 "mww 0x40000428 0" "mww 0x4000042C 666" "mww 0x40000414 1" "mww 0x40000410 0" "mww 0x4000040C 0x100" \
 "mww 0x400213DC 0x7f00" "mww 0x400213E4 0" "mww 0x400213D0 0x20090000" "mww 0x40021410 0x0002400A" "mww 0x40021414 0x451" \
 "mww 0x40021418 $N" "mww 0x4002141C 0x20090000" "mww 0x40021420 0x4202100C" "mww 0x4002144C 0x30018000" "mww 0x400213E4 0xC00001" "mww 0x40000400 1" \
 "sleep 50" "mdw 0x400213E0" "mdw 0x4202100C" "mdw 0x4202100C" "mdw 0x4202100C" | grep -aE '^0x|rror'
