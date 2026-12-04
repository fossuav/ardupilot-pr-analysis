# instruction count of the in-tree EKF3_predict_covariance(), from a firmware build's object file
import sys, struct, random
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn import arm_const as A

elf_path, cpu, ft, lim = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
fsz, fch = (8, 'd') if ft == 'double' else (4, 'f')
elf = ELFFile(open(elf_path, 'rb'))
syms = {s.name: s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
fn = [v for k, v in syms.items() if 'EKF3_predict_covariance' in k][0]
halt = syms['halt_here'] & ~1
if cpu == 'a15':
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_A15)
    uc.reg_write(A.UC_ARM_REG_C1_C0_2, uc.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))
else:
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.ctl_set_cpu_model({'m33': A.UC_CPU_ARM_CORTEX_M33, 'm4': A.UC_CPU_ARM_CORTEX_M4}[cpu])
uc.reg_write(A.UC_ARM_REG_FPEXC, 0x40000000)
uc.mem_map(0x0, 0x100000)
uc.mem_map(0x20000000, 0x100000)
for seg in elf.iter_segments():
    if seg['p_type'] == 'PT_LOAD' and seg['p_filesz']:
        uc.mem_write(seg['p_paddr'], seg.data())

rnd = random.Random(7)
P, N, Q = 0x20001000, 0x20004000, 0x20008000
q = [rnd.gauss(0, 1) for _ in range(4)]; qn = sum(x*x for x in q) ** 0.5
dt = 0.012
vecs = [[x/qn for x in q],
        [rnd.uniform(-.1, .1) for _ in range(3)],      # delAng, bias corrected
        [rnd.uniform(-.3, .3) for _ in range(3)],      # delVel, bias corrected
        [(dt*.015)**2]*3, [(dt*.35)**2]*3]
addrs = []
a = Q
for v in vecs:
    uc.mem_write(a, struct.pack('<%d%s' % (len(v), fch), *v))
    addrs.append(a)
    a += 64
sig = [.02]*4 + [.5]*3 + [3]*3 + [2e-4]*3 + [2e-3]*3 + [.02]*3 + [.01]*3 + [1]*2
Pm = [[sig[i]*sig[j]*(1.0 if i == j else 0.3*rnd.uniform(-1, 1)) for j in range(24)] for i in range(24)]
for i in range(24):
    for j in range(i):
        Pm[i][j] = Pm[j][i]
uc.mem_write(P, struct.pack('<%d%s' % (576, fch), *[x for r in Pm for x in r]))

sp = 0x20100000 - 64
uc.mem_write(sp, struct.pack('<5I', *addrs))
uc.reg_write(A.UC_ARM_REG_SP, sp)
uc.reg_write(A.UC_ARM_REG_R0, P)
uc.reg_write(A.UC_ARM_REG_R1, N)
uc.reg_write(A.UC_ARM_REG_R2, lim)
uc.reg_write(A.UC_ARM_REG_R3, 0)
if ft == 'double':
    uc.reg_write(A.UC_ARM_REG_D0, struct.unpack('<Q', struct.pack('<d', dt))[0])
else:
    uc.reg_write(A.UC_ARM_REG_S0, struct.unpack('<I', struct.pack('<f', dt))[0])
uc.reg_write(A.UC_ARM_REG_LR, halt | 1)
count = [0]
uc.hook_add(UC_HOOK_CODE, lambda u, a, s, d: count.__setitem__(0, count[0] + 1))
uc.emu_start(fn | 1, halt, count=10_000_000)
out = struct.unpack('<%d%s' % (576, fch), uc.mem_read(N, 576*fsz))
print(count[0], ' '.join('%.9g' % out[i*24+j] for (i, j) in [(0, 0), (4, 6), (5, 20), (9, 9), (lim, lim)]))
