import sys, re
want_v = float(sys.argv[1]); path = sys.argv[2]; pat = sys.argv[3]
sys.argv = ['x', 'report']
import fold32995 as F
F.NEW_CHIBIOS = F.ls_tree(F.HEAD)["modules/ChibiOS"][2]
for n, v in F.NEW:
    if v != want_v:
        continue
    ents, changed = F.transform(n, v, [])
    text = changed[path][1] if path in changed else F.blob_text(ents[path][2])
    lines = text.splitlines()
    for i, l in enumerate(lines):
        if re.search(pat, l):
            print(f"--- line {i+1}")
            print("\n".join(lines[max(0, i-6):i+8]))
