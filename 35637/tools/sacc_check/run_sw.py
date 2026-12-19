import ast, concurrent.futures, os, re, shutil, subprocess, sys
import numpy as np
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import replay_fleet as rf
D = os.environ.get('FORENSIC_DIR', '.')
RT7 = RRP = None
OUR_T7 = 256 | 512 | 1024
OUR_RP = 16 | 32 | 64
ARMS_T7 = {'off': 0, 'base': 16, 't03': 16, 't12': 16, 'g05': 16, 'g2': 16}
ARMS_RP = ARMS_T7
# SW_PASS names the output directory under FORENSIC_DIR, SW_ARMS picks arms, SW_PARMS adds Replay
# parameter overrides, e.g. SW_PASS=sw25 SW_ARMS='off base t12' SW_PARMS='EK3_GLITCH_RAD=25'
PASS = os.environ.get('SW_PASS', 'sw')
WANT_ARMS = os.environ.get('SW_ARMS', '').split() or list(ARMS_T7)
# any other arm name runs Replay.sw_<name> with bit 4
for a in WANT_ARMS:
    ARMS_T7.setdefault(a, 16)
BIN = {a: D + '/Replay.sw_' + ('base' if a == 'off' else a) for a in ARMS_T7}
EXTRA = [a for kv in os.environ.get('SW_PARMS', '').split() for a in ('--parm', kv)]

def opts_of(path):
    data = open(path, 'rb').read(6 * 1024 * 1024)
    i = data.find(b'EK3_OPTIONS\0')
    import struct
    return int(struct.unpack_from('<f', data, i + 16)[0]) if i > 0 else 0

logs = []
fp = open(D + '/acro/fingerprint.txt').read().splitlines()
for line in fp:
    name = line.split()[0]
    if ' replay 1 ' in line:
        logs.append(('acro:' + name.replace('.bin', ''), D + '/acro/logs/' + name, 't7'))
for n in ('m13', 'm14', 'm15', 'm16', 'm22', 'm25', 'm26', 'm27', 'o113', 'o114', 'o115'):
    logs.append(('lag:' + n, D + '/lag/' + n + '.bin', 't7'))
for n in ('rp29', 'rp30', 'rp31', 'rp32', 'rp34', 'rp35'):
    logs.append(('lag:' + n, D + '/lag/' + n + '.bin', 'rp'))
acro = [l for l in logs if l[0].startswith('acro:')][:20]
logs = [l for l in logs if not l[0].startswith('acro:')] + acro
logs = [l for l in logs if l[0] not in ('lag:m22', 'lag:m25', 'lag:m26', 'lag:m27', 'lag:o115')]
jobs = []
for label, path, tree in logs:
    base = opts_of(path) & ~(OUR_T7 | OUR_RP)
    for arm, bit in (ARMS_T7 if tree == 't7' else ARMS_RP).items():
        if arm not in WANT_ARMS:
            continue
        jobs.append((label, path, tree, arm, base | bit))

def run(job):
    label, path, tree, arm, opts = job
    out = os.path.join(D, PASS, 'out', '%s-%s.npz' % (label.replace(':', '_'), arm))
    if os.path.exists(out):
        return label, arm, 'done'
    wd = os.path.join(D, PASS, 'work-%s-%s' % (label.replace(':', '_'), arm))
    shutil.rmtree(wd, ignore_errors=True)
    os.makedirs(wd)
    try:
        p = subprocess.run(['nice', '-n', '10', BIN[arm], '--force-ekf3', '--parm', 'EK3_OPTIONS=%d' % opts] + EXTRA + [path],
                           cwd=wd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, errors='replace', timeout=5400)
        rc, text = p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        rc, text = -9, ''
    hg = []
    ekf = []
    for line in text.splitlines():
        if line.startswith('XHGF,'):
            f = line.split(',')
            if len(f) >= 18:
                hg.append([float(v) for v in f[1:18]])
        elif 'EKF3' in line and not line.startswith('X'):
            ekf.append(line.strip())
    x1 = np.zeros((0, 5))
    x4 = np.zeros((0, 5))
    logdir = os.path.join(wd, 'logs')
    if os.path.isdir(logdir):
        bins = sorted(f for f in os.listdir(logdir) if f.upper().endswith('.BIN'))
        if bins:
            rf.WANT = ('XKF1', 'XKF4', 'XKF5')
            r = rf.parse_bin(os.path.join(logdir, bins[-1]))
            x1 = np.array([[x['TimeUS'], x['C'], x['VN'], x['VE'], x['VD']] for x in r['XKF1'] if 'VD' in x and x.get('C', 0) >= 100] or np.zeros((0, 5)))
            x4 = np.array([[x['TimeUS'], x['C'], x['SV'], x['SS'], x['PI']] for x in r['XKF4'] if x.get('C', 0) >= 100 and 'PI' in x] or np.zeros((0, 5)))
    np.savez_compressed(out + '.tmp.npz', hg=np.array(hg) if hg else np.zeros((0, 17)), x1=x1, x4=x4, ekf=np.array(ekf, dtype=object), rc=rc, opts=opts)
    os.rename(out + '.tmp.npz', out)
    shutil.rmtree(wd, ignore_errors=True)
    return label, arm, 'rc=%d hg=%d' % (rc, len(hg))

if __name__ == '__main__':
    print(len(jobs), 'replays', flush=True)
    with concurrent.futures.ProcessPoolExecutor(8) as ex:
        for res in ex.map(run, jobs):
            print(*res, flush=True)
