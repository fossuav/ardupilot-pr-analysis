import re, sys, collections
sys.argv = ['x', 'report']
import fold32995 as F
F.NEW_CHIBIOS = F.ls_tree(F.HEAD)["modules/ChibiOS"][2]
PAT = re.compile(r'RP_VREG_VSEL|RP_QMI_MIN_DESELECT\b|RP_QMI_CONT_READ_MODE|rp2350_vreg_init|ring\s+osc|cont_read_active|VSEL=|capped at CLKDIV|capping it')
hits = collections.defaultdict(list)
for n, v in F.NEW:
    ents, changed = F.transform(n, v, [])
    WATCH = [F.DEV, F.MCU] + [F.HW + b + '/hwdef.dat' for b in ('Pico2', 'Laurel', 'RPI_UAVFC')]
    for path in WATCH:
        if path not in ents:
            continue
        text = changed[path][1] if path in changed else F.blob_text(ents[path][2])
        for m in PAT.finditer(text):
            line = text.count('\n', 0, m.start()) + 1
            hits[(path, m.group(0))].append(v)
# also unchanged files that mention the old names
for path, pat in sorted(hits):
    vs = hits[(path, pat)]
    print(f"{path}: {pat!r} v {min(vs)}..{max(vs)} ({len(vs)})")
