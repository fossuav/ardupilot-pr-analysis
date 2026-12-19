"""Combined pass dirs for off / 0.6 s / 1.2 s: SFD-tree logs from ab(25), t8ab|t8x25 (t6), t8x(25) (t12);
master-replayable RP2350 logs from sw(25)."""
import os, sys
D = sys.argv[1]
for name, offp, t6p, t12p, rp in (('cmb0', 'ab', ('t8ab', 't8'), ('t8x', 't12'), 'sw'),
                                  ('cmb25', 'ab25', ('t8x25', 't6'), ('t8x25', 't12'), 'sw25')):
    out = os.path.join(D, name, 'out')
    os.makedirs(out, exist_ok=True)
    n = 0
    for f in sorted(os.listdir(os.path.join(D, t12p[0], 'out'))):
        if not f.endswith('-' + t12p[1] + '.npz'):
            continue
        stem = f[:-len('-' + t12p[1] + '.npz')]
        srcs = {'off': os.path.join(D, offp, 'out', stem + '-off.npz'),
                't6': os.path.join(D, t6p[0], 'out', stem + '-' + t6p[1] + '.npz'),
                't12': os.path.join(D, t12p[0], 'out', f)}
        if not all(os.path.exists(p) for p in srcs.values()):
            print('missing', stem); continue
        for a, p in srcs.items():
            dst = os.path.join(out, stem + '-' + a + '.npz')
            if not os.path.lexists(dst):
                os.symlink(p, dst)
        n += 1
    for f in sorted(os.listdir(os.path.join(D, rp, 'out'))):
        if f.startswith('lag_rp') and f.endswith('-off.npz'):
            stem = f[:-len('-off.npz')]
            for a, src in (('off', 'off'), ('t6', 'base'), ('t12', 't12')):
                dst = os.path.join(out, stem + '-' + a + '.npz')
                if not os.path.lexists(dst):
                    os.symlink(os.path.join(D, rp, 'out', stem + '-' + src + '.npz'), dst)
            n += 1
    print(name, n, 'logs')
