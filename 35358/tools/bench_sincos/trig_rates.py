"""sinf/cosf call rates by calling function from the TRIG lines of @SYS/threads.txt windows: trig_rates.py ELF RUNDIR [window_s]"""
import collections, glob, re, subprocess, sys
elf, run = sys.argv[1], sys.argv[2]
window_s = float(sys.argv[3]) if len(sys.argv) > 3 else 30.0
files = sorted(glob.glob(f"{run}/threads_[0-9].txt"))
calls = collections.Counter()
for f in files:
    for m in re.finditer(r"TRIG (sinf|cosf) 0x([0-9a-fA-F]+) (\d+)", open(f, errors="replace").read()):
        calls[(m.group(1), int(m.group(2), 16))] += int(m.group(3))
addrs = sorted({a for _, a in calls})
names = {}
if addrs:
    out = subprocess.check_output(["arm-none-eabi-addr2line", "-f", "-C", "-e", elf] + [hex((a & ~1) - 2) for a in addrs], text=True).splitlines()
    for i, a in enumerate(addrs):
        names[a] = re.sub(r"\(.*", "", out[2 * i]) + "  " + out[2 * i + 1].split("/")[-1]
secs = window_s * len(files)
per_fn = collections.Counter()
for (fn, a), n in calls.items():
    per_fn[names.get(a, hex(a))] += n
total = sum(calls.values())
print(f"{run.split('/')[-1]}: {len(files)} windows, {total / secs:.0f} sinf+cosf calls/s")
for name, n in per_fn.most_common(20):
    print(f"  {n / secs:9.1f}/s  {name}")
