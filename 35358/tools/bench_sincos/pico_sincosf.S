/*
 * Bench only: the Pico SDK's M33 sincosf, sinf and cosf and the range
 * reduction they use, from pico-sdk 2.1.1
 * src/rp2_common/pico_float/float_sci_m33_vfp.S (the fsin_fcos and
 * frrcore_v sections, unchanged). The entry points are renamed pico_*, and
 * the sections are .ramtext.* so that common_rp2350_smp.ld copies them to
 * SRAM. Soft-float calling convention: the angle's bit pattern in r0, the
 * sine and cosine pointers in r1 and r2.
 *
 * Copyright (c) 2024 Raspberry Pi (Trading) Ltd.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 */

.syntax unified
.cpu cortex-m33
.fpu fpv5-sp-d16
.thumb

.macro float_section name
.section .ramtext.pico_\name, "ax", %progbits
.endm

.macro float_wrapper_section func
float_section \func
.endm

.macro wrapper_func x
.global pico_\x
.type pico_\x,%function
.thumb_func
pico_\x:
.endm


@ load a 32-bit constant n into register rx
.macro movlong rx,n
 movw \rx,#(\n)&0xffff
 movt \rx,#((\n)>>16)&0xffff
.endm

float_section frrcore_v

// 1/2π to plenty of accuracy
.long 0                      @ this allows values of e down to -32
rtwopi:
.long 0,0
.long 0x28BE60DB, 0x9391054A, 0x7F09D5F4, 0x7D4D3770, 0x36D8A566, 0x4F10E410

@ input:
@ r0 mantissa m Q23
@ r1 exponent e>=-32, typically offset by +9
@ output:
@ r0..r1 preserved
@ r6 range reduced result in revolutions Q32
@ r2,r3,r4,r5 trashed
.thumb_func
frr_core:
 adr r2,rtwopi
 asrs r3,r1,#5               @ k=e/32, k<=5 for e offsets up to 9+32
 add r2,r2,r3,lsl#2          @ p
 and r3,r1,#31               @ s=e%32
 mov r4,#1
 lsls r4,r4,r3               @ 1<<s
 umull r3,r4,r4,r0
@ r2    p
@ r3:r4 u0:u1 = m<<(e%32); u1 is never more than 2<<23
 ldr r5,[r2,#12]             @ a0=p[3]
 umull r5,r6,r5,r4           @ r0=a0*u1 hi, discard lo
@ r6  r0
 ldr r5,[r2,#8]              @ a1=p[2]
 mla r6,r5,r4,r6             @ a1*u1 lo, discard hi
 umlal r5,r6,r5,r3           @ a1*u0 hi, discard lo
@ r6  r0
 ldr r5,[r2,#4]              @ a2=p[1]
 mla r6,r5,r3,r6             @ r0+=a2*u0
 bx r14


float_wrapper_section fsin_fcos

30:
 lsls r1,r0,#9
 bne 1f                      @ NaN? return it
 orrs r0,r0,#0x80000000      @ Inf: make a NaN
1:
 orrs r0,r0,#0x00400000      @ set top mantissa bit of NaN
 bx r14

@ heavy-duty range reduction
@ here x≥256, -e in r1
40:
 push {r4-r7,r14}
 movs r3,#1
 bfi r0,r3,#23,#9            @ insert implied 1 in mantissa, clear sign
 rsb r1,#9                   @ e+9
 mov r7,#0x7e                @ this will be the exponent of the reduced angle - 1
42:
 bl frr_core
@ here r6 is revolutions Q32
 lsrs r3,r6,#30              @ quadrant count
 adcs r3,r3,#0               @ rounded
 add r12,r12,r3
 subs r6,r6,r3,lsl#30        @ reduced angle/2π Q32 -.125≤x<+.125
@ comment out from here...
 lsls r2,r6,#2               @ Q34
 it cs
 rsbcs r2,r2,#0              @ absolute value
 cmp r2,#1<<28               @ big enough for accuracy?
 bhs 41f
@ ... to here for slightly better accuracy
43:
 adds r1,r1,#2               @ try again with increased exponent
 bl frr_core
 eors r2,r6,r6,asr#32        @ absolute value
 adc r2,r2,#0
 cmp r2,#1<<28               @ big enough yet?
 bhs 44f
 subs r7,r7,#2
 bpl 43b                     @ safety net
44:

41:
 ldr r4,=0xC90FDAA2          @ 2π Q29
 umull r2,r4,r2,r4           @ r4 has reduced angle Q34+Q29-Q32=Q31
@ add r4,r4,r2,lsr#31
 clz r2,r4                   @ normalise
 lsls r4,r4,r2
 lsrs r4,r4,#8
 sub r2,r7,r2
 adc r0,r4,r2,lsl#23         @ with rounding
 lsrs r1,r0,#23              @ re-extract exponent as there may have been a carry into it
 rsbs r1,r1,#0x7f            @ prepare exponent for re-entry
 lsrs r6,r6,#31
 add r3,r0,r6,lsl#31         @ apply sign of reduced angle
 pop {r4-r7,r14}
 b 5f                        @ re-enter with no risk of looping

.ltorg

@ light-duty range reduction
@ here argument ≥1
@ r0: argument
@ r1: -e
@ r12: quadrant count
@ required result is sin(r0+r12*π/2)
10:
 cmn r1,#0x80
 beq 30b                     @ Inf/NaN
 bics r2,r0,r12,lsl#31       @ negative argument,doing sin -> +2 quadrants
 it mi
 addmi r12,r12,#2
 bic r0,r0,#0x80000000       @ make positive: original sign is now captured in quadrant count in r12

@ this may not actually be faster than doing it in integer registers
 vmov s0,r0
 adr r2,k_sc4
 vldmia r2!,{s5-s7}
@ vmul.f32 s4,s4,s0          @ this accurate calculation of the quadrant count does not seem necessary
@ vfma.f32 s4,s5,s0
 vmul.f32 s4,s5,s0           @ this is BALGE
 cmn r1,#8                   @ ≥256?
 vrintn.f32.f32 s4,s4        @ round to quadrant count: x<256 so count≤163
 ble 40b                     @ then do heavy-duty range reduction
 vfms.f32 s0,s4,s7
 vfms.f32 s0,s4,s6 
 vmov r3,s0                  @ reduced angle
 vcvt.s32.f32 s3,s4
 ubfx r2,r3,#23,#8           @ get exponent
 cmp r2,#0x78
 blo 40b                     @ very small result? use heavy-duty reduction to get a more accurate answer
 rsbs r1,r2,#0x7f            @ ready for re-entry
 vmov r2,s3                  @ integer quadrant count
 add r12,r12,r2
@ prepare to re-enter with no risk of looping
 b 5f

k_sc4:
@ 2/π=0.A2F9836E4E441529FC...
.word 0x3f22f983             @ 2/π
@ π/2=1.921FB54442D1846989...
.word 0xb695777a,0x3fc91000  @ these two add up to π/2 with error ~1.6e-13

wrapper_func sincosf

 push {r0-r2,r14}
 ubfx r1,r0,#23,#8
 cmp r1,#0xff                @ Inf/NaN?
 beq 2f
 bl cosf_entry               @ this will exit via 1f or 2f...
 pop {r1-r2,r14}
 str r0,[r14]
@ here C is still set from lsrs r12,r12,#1
 bcs 1f
 mvns r1,r1
 eor r12,r12,r1,lsr#31
@ this is fsc_costail:
@ here calculate cos φ+ε = cosθ
 vmul.f32 s5,s7,s1           @ sinφ sinε
 vfma.f32 s5,s2,s6           @ sinφ sinε + cosφ(1-cosε)
 vsub.f32 s5,s6,s5           @ cosφ - (sinφ sinε + cosφ(1-cosε)) = cosφ cosε - sinφ sinε
 vmov.f32 r0,s5
 eor r0,r0,r12,lsl#31
 str r0,[r2]
 pop {r15}

1:
 eor r12,r12,r1,lsr#31
@ this is fsc_sintail:
@ here calculate sin φ+ε = sinθ
 vmul.f32 s4,s2,s7           @ sinφ(1-cosε)
 vfms.f32 s4,s6,s1           @ sinφ(1-cosε) - cosφ sinε
 eor r1,r12,r3,lsr#31        @ flip sign if (reduced) argument was negative
 vsub.f32 s4,s7,s4           @ cosφ sinε + sinφ cosε
 vmov.f32 r0,s4
 eor r0,r0,r1,lsl#31
 str r0,[r2]                 @ save cos result
 pop {r15}

@ sincos of Inf or NaN
2:
 lsls r1,r0,#9
 pop {r1-r3,r14}
 bne 1f                      @ NaN? return it
 orrs r0,r0,#0x80000000      @ Inf: make a NaN
1:
 orrs r0,r0,#0x00400000      @ set top mantissa bit of NaN
 str r0,[r2]                 @ both sin and cos results
 str r0,[r3]
 bx r14

wrapper_func sinf
@ r12b1..0: quadrant count
 movs r12,#0
 b 1f

wrapper_func cosf
.thumb_func
cosf_entry:
 movs r12,#1                 @ cos -> +1 quadrant
1:
 ubfx r1,r0,#23,#8           @ get exponent
 cbz r1,20f                  @ 0/denormal?
22:
 rsbs r1,r1,#0x7f
 bls 10b                     @ argument ≥1? needs reduction; also Inf/NaN handling
 bic r3,r0,r12,lsl#31        @ this would mess up NaNs so do it here
5:
@ here we have a quadrant count in r12 and a signed offset r0 from r12*π/2
 bic r0,r3,#0x80000000       @ this would mess up NaNs so do it here
 vmov s0,r0
 ubfx r0,r0,#18,#5           @ extract top of mantissa
 adds r0,r0,#32              @ insert implied 1
 lsrs r1,r0,r1               @ to fixed point Q5
 ldr r2,=k_sc3
 adcs r1,r1,#0               @ rounding
 vldmia r2!,{s8-s9}
 add r2,r2,r1,lsl#2          @ 12 bytes per entry
 add r2,r2,r1,lsl#3

 vldmia r2,{s5-s7}           @ φ, cosφ, sinφ
 vsub.f32 s1,s0,s5           @ ε
 vmul.f32 s2,s1,s1           @ ε²
 lsrs r12,r12,#1             @ computing cosine?
 vmul.f32 s3,s2,s1           @ ε³
 bcs 2f

 vmul.f32 s2,s2,s8           @ ε²/2! ~ 1-cosε
 vmul.f32 s3,s3,s9           @ ε³/3!
 vsub.f32 s1,s1,s3           @ ε-ε³/3! ~ sinε

@ here:
@ s1: sinε
@ s2: 1-cosε
@ s6: cosφ
@ s7: sinφ
@ r12: quadrant count
fsc_sintail:
@ here calculate sin φ+ε = sinθ
 vmul.f32 s4,s2,s7           @ sinφ(1-cosε)
 vfms.f32 s4,s6,s1           @ sinφ(1-cosε) - cosφ sinε
 eor r1,r12,r3,lsr#31        @ flip sign if (reduced) argument was negative
 vsub.f32 s4,s7,s4           @ cosφ sinε + sinφ cosε
 vmov.f32 r0,s4
 eor r0,r0,r1,lsl#31
 bx r14

20:
 and r0,r0,#0x80000000       @ make signed zero
 b 22b

.align 2
2:
 vmul.f32 s3,s3,s9           @ ε³/3!
 vsub.f32 s1,s1,s3           @ ε-ε³/3! ~ sinε
 vmul.f32 s2,s2,s8           @ ε²/2! ~ 1-cosε
fsc_costail:
@ here calculate cos φ+ε = cosθ
 vmul.f32 s5,s7,s1           @ sinφ sinε
 vfma.f32 s5,s2,s6           @ sinφ sinε + cosφ(1-cosε)
 vsub.f32 s5,s6,s5           @ cosφ - (sinφ sinε + cosφ(1-cosε)) = cosφ cosε - sinφ sinε
 vmov.f32 r0,s5
 eor r0,r0,r12,lsl#31
 bx r14

.align 3
k_sc3:
.word 0x3EFFFEC1             @ ~ 1/2! with PMC
.word 0x3e2aaa25             @ ~ 1/3! with PMC

trigtab2:
//      φ          cos φ      sin φ
.word 0x00000000,0x3f800000,0x00000000
.word 0x3cfcc961,0x3f7fe0cd,0x3cfcbf1c           @ φ=0.03085774 : cos φ=3feffc199ff28ef4 33.3b; sin φ=3f9f97e38006c678 39.2b
.word 0x3d810576,0x3f7f7dfe,0x3d80ef9e           @ φ=0.06299870 : cos φ=3fefefbfc00d6b6d 33.3b; sin φ=3fb01df3c000dfd5 40.2b
.word 0x3dbf0c09,0x3f7ee30f,0x3dbec522           @ φ=0.09328467 : cos φ=3fefdc61dff4f58e 33.5b; sin φ=3fb7d8a43ffdf9ac 39.0b
.word 0x3dff24b6,0x3f7e0414,0x3dfe7be2           @ φ=0.12458174 : cos φ=3fefc0827fdaf90f 31.8b; sin φ=3fbfcf7c3ff9dd0c 37.4b
.word 0x3e1f0713,0x3f7ceb48,0x3e1e63a0           @ φ=0.15530042 : cos φ=3fef9d68ffe680a0 32.3b; sin φ=3fc3cc73fffa6d09 36.5b
.word 0x3e40306d,0x3f7b811d,0x3e3f1015           @ φ=0.18768473 : cos φ=3fef70239fe32301 32.1b; sin φ=3fc7e2029ffdbc2c 37.8b
.word 0x3e60ada2,0x3f79dccf,0x3e5ee13e           @ φ=0.21941236 : cos φ=3fef3b99e023f5aa 31.8b; sin φ=3fcbdc27bffe216d 38.1b
.word 0x3e800d7b,0x3f7808fa,0x3e7d7196           @ φ=0.25010285 : cos φ=3fef011f401572a6 32.6b; sin φ=3fcfae32c00328bb 37.3b
.word 0x3e8f986e,0x3f75ff65,0x3e8db868           @ φ=0.28045982 : cos φ=3feebfeca0aaaf99 29.6b; sin φ=3fd1b70cfffc1468 36.0b
.word 0x3e9fe1f4,0x3f739e93,0x3e9d4bfd           @ φ=0.31227076 : cos φ=3fee73d25fbf733b 31.0b; sin φ=3fd3a97fa0002ced 40.5b
.word 0x3eb054c6,0x3f70f7ae,0x3eacddb3           @ φ=0.34439677 : cos φ=3fee1ef5bfcf70cb 31.4b; sin φ=3fd59bb65fff5c30 38.6b
.word 0x3ebf89c5,0x3f6e4b60,0x3ebb1a0a           @ φ=0.37409797 : cos φ=3fedc96bffdebb8a 31.9b; sin φ=3fd763414003344b 36.3b
.word 0x3ecfc426,0x3f6b35ca,0x3eca1c63           @ φ=0.40579337 : cos φ=3fed66b93fe27dc6 32.1b; sin φ=3fd9438c5ffe5d45 37.3b
.word 0x3ee054f2,0x3f67d166,0x3ed93907           @ φ=0.43814808 : cos φ=3fecfa2cbffc16e9 35.0b; sin φ=3fdb2720dffef5b6 37.9b
.word 0x3eeff0dd,0x3f64664b,0x3ee74116           @ φ=0.46863452 : cos φ=3fec8cc95f714272 29.8b; sin φ=3fdce822c00479ad 35.8b
.word 0x3f002b31,0x3f609488,0x3ef5c30f           @ φ=0.50065905 : cos φ=3fec1290ffc99208 31.2b; sin φ=3fdeb861dfff3932 38.4b
.word 0x3f07e407,0x3f5cc5a2,0x3f01992b           @ φ=0.53082317 : cos φ=3feb98b44034cd46 31.3b; sin φ=3fe033255ffff628 41.7b
.word 0x3f101fc5,0x3f587d8f,0x3f08a165           @ φ=0.56298476 : cos φ=3feb0fb1e0ceda6f 29.3b; sin φ=3fe1142c9ffd5ae4 35.6b
.word 0x3f17f68a,0x3f5434b5,0x3f0f31ca           @ φ=0.59360564 : cos φ=3fea8696a038a06f 31.2b; sin φ=3fe1e639400269fb 35.7b
.word 0x3f1fffe2,0x3f4f9b59,0x3f15c8d7           @ φ=0.62499821 : cos φ=3fe9f36b1f428363 29.4b; sin φ=3fe2b91ae001d55d 36.1b
.word 0x3f280646,0x3f4acf6b,0x3f1c37c4           @ φ=0.65634573 : cos φ=3fe959ed61449f08 28.7b; sin φ=3fe386f87ffd9617 35.7b
.word 0x3f303041,0x3f45b9e0,0x3f229ae4           @ φ=0.68823630 : cos φ=3fe8b73c0047ae7a 30.8b; sin φ=3fe4535c7ffdf1ac 36.0b
.word 0x3f381da7,0x3f4098ca,0x3f28a620           @ φ=0.71920246 : cos φ=3fe81319402ae6e1 31.6b; sin φ=3fe514c3ffff423c 37.4b
.word 0x3f3fc72f,0x3f3b76ac,0x3f2e564a           @ φ=0.74913305 : cos φ=3fe76ed5809d419f 29.7b; sin φ=3fe5cac93fffaf1d 38.7b
.word 0x3f4813db,0x3f35b6cc,0x3f34526b           @ φ=0.78155297 : cos φ=3fe6b6d9800e8b52 33.1b; sin φ=3fe68a4d5ffe89fc 36.5b
.word 0x3f4fc779,0x3f30352f,0x3f39b4d0           @ φ=0.81163746 : cos φ=3fe606a5dfdc2b5b 31.8b; sin φ=3fe73699fffd7fc8 35.7b
.word 0x3f57dd52,0x3f2a4170,0x3f3f2d91           @ φ=0.84322083 : cos φ=3fe5482e011ba752 28.9b; sin φ=3fe7e5b21ffcb223 35.3b
.word 0x3f5fce26,0x3f243e9f,0x3f445dc3           @ φ=0.87423933 : cos φ=3fe487d3e0b9864b 29.5b; sin φ=3fe88bb85ffde6d5 35.9b
.word 0x3f6825f1,0x3f1dc250,0x3f499d1c           @ φ=0.90682894 : cos φ=3fe3b849ffea9b8f 32.6b; sin φ=3fe933a38002730d 35.7b
.word 0x3f703be1,0x3f175041,0x3f4e7ebf           @ φ=0.93841368 : cos φ=3fe2ea0820791b4e 30.1b; sin φ=3fe9cfd7e0053e65 34.6b
.word 0x3f781078,0x3f10ed71,0x3f5306af           @ φ=0.96900129 : cos φ=3fe21dae1fdea23e 31.9b; sin φ=3fea60d5e001b90b 36.2b
.word 0x3f7ff4d4,0x3f0a5aa7,0x3f57649b           @ φ=0.99982953 : cos φ=3fe14b54deeaa407 28.9b; sin φ=3feaec9360012825 36.8b

