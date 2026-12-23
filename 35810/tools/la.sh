#!/bin/bash
# la.sh D|E arr out.bin : 32768 samples of GPIOx->IDR at 250MHz/(arr+1), using GPDMA2 channel 7 paced by TIM3
S=$(dirname $(readlink -f $0)); case $1 in A) G=0x42020010;; B) G=0x42020410;; D) G=0x42020C10;; E) G=0x42021010;; esac
B=0x20090000; O=$(wslpath -w $(dirname $3))\\$(basename $3); O=${O//\\//}
us=$(( 32768*($2+1)/250 )); ms=$(( us/1000+20 ))
$S/oocd.sh "mww 0x44020C9C [expr {[lindex [read_memory 0x44020C9C 32 1] 0] | 2}]" \
 "mww 0x40000400 0" "mww 0x40000428 0" "mww 0x4000042C $2" "mww 0x40000414 1" "mww 0x40000410 0" "mww 0x4000040C 0x100" \
 "mww 0x400213E4 2" "mww 0x400213DC 0x7f00" "mww 0x400213E4 0" \
 "mww 0x40021410 0x40090001" "mww 0x40021414 81" "mww 0x40021418 65520" "mww 0x4002141C $G" "mww 0x40021420 $B" "mww 0x4002144C 0" \
 "mww 0x400213E4 0xC00001" "mww 0x40000400 1" "sleep $ms" "mdw 0x400213E0" "mdw 0x40021418" "dump_image {$O} $B 65520" \
 "mww 0x40000400 0" "mww 0x4000040C 0" "mww 0x400213E4 2" | grep -aE '^0x|rror|dumped'
