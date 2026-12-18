import ast, concurrent.futures, os, re, shutil, subprocess, sys
import numpy as np
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import replay_fleet as rf
D = os.environ.get('FORENSIC_DIR', '.')
# AB_PASS names the pass's directory under FORENSIC_DIR ('ab' as flown, 'ab25' for EK3_GLITCH_RAD 25);
# AB_PARMS adds Replay parameter overrides, e.g. 'EK3_GLITCH_RAD=25'
PASS = os.environ.get('AB_PASS', 'ab')
EXTRA = [a for kv in os.environ.get('AB_PARMS', '').split() for a in ('--parm', kv)]
RT7, RRP = D + '/Replay.ab.topup7', D + '/Replay.ab.rp2350'
OUR_T7 = 256 | 512 | 1024
OUR_RP = 16 | 32 | 64
ARMS_T7 = {'off': 0, 'b8': 256, 'sg': 512, 'sa': 1024}
ARMS_RP = {'off': 0, 'b8': 16, 'sg': 32, 'sa': 64}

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
jobs = []
for label, path, tree in logs:
    base = opts_of(path) & ~(OUR_T7 if tree == 't7' else OUR_RP)
    for arm, bit in (ARMS_T7 if tree == 't7' else ARMS_RP).items():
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
        p = subprocess.run(['nice', '-n', '10', RT7 if tree == 't7' else RRP, '--force-ekf3', '--parm', 'EK3_OPTIONS=%d' % opts] + EXTRA + [path],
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
