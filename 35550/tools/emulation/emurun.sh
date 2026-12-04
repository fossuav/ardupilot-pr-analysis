#!/bin/bash
COMMON="-mthumb -fsingle-precision-constant -fno-math-errno -ffunction-sections -fdata-sections -fno-exceptions -fno-rtti -fomit-frame-pointer -falign-functions=16 -fno-strict-aliasing -I."
for t in "rpo2 m33 cortex-m33 fpv5-sp-d16 float" "h7d a15 cortex-m7 fpv5-d16 double" "f4f m4 cortex-m4 fpv4-sp-d16 float"; do
  set -- $t
  arm-none-eabi-g++ $COMMON -mcpu=$3 -mfpu=$4 -mfloat-abi=hard -O2 -fno-builtin -c stub.cpp -o $1_stub.o
  for v in native loop3 loop4; do
    arm-none-eabi-g++ -mthumb -mcpu=$3 -mfpu=$4 -mfloat-abi=hard -nostdlib -nostartfiles -Wl,-Ttext=0x10000 -Wl,-e,0 -Wl,--no-gc-sections $1_$v.o $1_stub.o -lgcc -o $1_$v.elf 2>&1 | grep -v 'cannot find entry'
    for lim in 15 21 23; do printf "%-5s %-6s lim %2d: " $1 $v $lim; ../venv/bin/python -I emu.py $1_$v.elf $2 $5 $lim; done
  done
done
