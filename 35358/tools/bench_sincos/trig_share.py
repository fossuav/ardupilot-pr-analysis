"""Share of PC samples in libm's sine/cosine family, per core: trig_share.py ELF RUNDIR..."""
import bisect, re, subprocess, sys
elf = sys.argv[1]
syms = []
for line in subprocess.check_output(["arm-none-eabi-nm", "-S", "-n", "-C", elf], text=True, errors="replace").splitlines():
    p = line.split(None, 3)
    if len(p) == 4 and p[2] in "tTwW":
        syms.append((int(p[0], 16) & ~1, int(p[1], 16), re.sub(r"\(.*", "", p[3])))
syms.sort(); starts = [s[0] for s in syms]
TRIG = re.compile(r"^(sinf|cosf|sincosf|__kernel_sinf|__kernel_cosf|__ieee754_rem_pio2f|__kernel_rem_pio2f)$|_(sinf|cosf|rem_pio2f)_veneer")
def name(pc):
    i = bisect.bisect_right(starts, pc) - 1
    if i < 0: return None
    a, sz, n = syms[i]
    return n if pc < a + max(sz, 1) else None
for d in sys.argv[2:]:
    for core in (0, 1):
        n = t = 0; by = {}
        for line in open(f"{d}/pcsr{core}.txt", errors="replace"):
            line = line.strip()
            if not line or line.startswith("#"): continue
            try: v = int(line.split()[0], 16) & ~1
            except ValueError: continue
            if v == 0xFFFFFFFE: continue
            n += 1; nm = name(v)
            if nm and TRIG.search(nm):
                t += 1; by[nm] = by.get(nm, 0) + 1
        print(f"{d.split('/')[-1]} core{core}: libm sin/cos family {100*t/n:.2f}% of samples  " + ", ".join(f"{k} {100*v/n:.2f}" for k, v in sorted(by.items(), key=lambda kv: -kv[1])))
