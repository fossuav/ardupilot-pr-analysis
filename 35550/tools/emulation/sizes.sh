#!/bin/bash
# compare native vs loop .text+.rodata and stack frame for several ARM targets
COMMON="-mthumb -fsingle-precision-constant -fno-math-errno -ffunction-sections -fdata-sections -fno-exceptions -fno-rtti -fomit-frame-pointer -falign-functions=16 -fno-strict-aliasing -I."
sz() { arm-none-eabi-size -A "$1" | awk '/^\.text/{s+=$2} /^\.rodata/{s+=$2} END{print s}'; }
fr() { grep -o 'frame size of [0-9]*' "$1" | grep -o '[0-9]*$' | sort -n | tail -n 1; }
build() { # tag label cpu fpu ft opt
  for v in native loop3 loop4; do
    arm-none-eabi-g++ $COMMON -mcpu=$3 -mfpu=$4 -mfloat-abi=hard -DFT=$5 -DNS=x $6 -Wframe-larger-than=1 -c $v.cpp -o $1_$v.o 2> $1_$v.warn
  done
  printf "%-26s native %6s B (stack %4s)  loop3 %5s B (stack %4s)  loop4 %5s B (stack %4s)\n" "$2" "$(sz $1_native.o)" "$(fr $1_native.warn)" "$(sz $1_loop3.o)" "$(fr $1_loop3.warn)" "$(sz $1_loop4.o)" "$(fr $1_loop4.warn)"
}
build h7d "H7 double -Os (M7)" cortex-m7 fpv5-d16 double -Os
build f7f "F7 float -Os (M7)" cortex-m7 fpv5-sp-d16 float -Os
build f4f "F4 float -Os (M4)" cortex-m4 fpv4-sp-d16 float -Os
build rpo2 "RP2350 float -O2 (M33)" cortex-m33 fpv5-sp-d16 float -O2
build rpos "RP2350 float -Os (M33)" cortex-m33 fpv5-sp-d16 float -Os
