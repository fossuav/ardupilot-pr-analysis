"""Replay every corpus log twice through one Replay: EK3_OPTIONS as the log had it with the
GPS high-g bit cleared (off) and set (on), keeping every other bit. Saves the re-run cores'
XKF1 and XKF4, the GPS, the MSG and Replay's EKF3 lines per log and arm.

usage: corpus_ab.py REPLAY LIST OUTDIR BIT [JOBS]
"""
import concurrent.futures, os, pickle, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.environ['REPLAY_FLEET_DIR'])
import replay_fleet as rf

rf.WANT = ('XKF1', 'XKF4', 'XKF5', 'GPS', 'MSG')  # parse_bin filters XKF5 itself
REPLAY, LIST, OUT, BIT = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
JOBS = int(sys.argv[5]) if len(sys.argv) > 5 else 8


def opts_of(path):
    """EK3_OPTIONS from the first PARM record that carries it, 0 if none."""
    data = open(path, 'rb').read(8 * 1024 * 1024)
    i = data.find(b'EK3_OPTIONS\0')
    if i < 0:
        return 0
    try:
        return int(struct.unpack_from('<f', data, i + 16)[0])
    except struct.error:
        return 0


def one(job):
    idx, log, arm = job
    dst = os.path.join(OUT, '%04d-%s.pkl' % (idx, arm))
    if os.path.exists(dst):
        return idx, arm, 'done'
    base = opts_of(log) & ~BIT
    opts = base | BIT if arm == 'on' else base
    d = tempfile.mkdtemp(prefix='ab', dir=OUT)
    try:
        proc = subprocess.run(['nice', '-n', '10', REPLAY, '--force-ekf3', '--parm', 'EK3_OPTIONS=%d' % opts, log],
                              cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, errors='replace', timeout=3600)
        rc, text = proc.returncode, proc.stdout
    except subprocess.TimeoutExpired:
        rc, text = -9, ''
    res = {'log': log, 'rc': rc, 'opts': opts, 'ekf': [l.strip() for l in text.splitlines() if 'EKF3' in l],
           'tail': text[-1500:]}
    logdir = os.path.join(d, 'logs')
    bins = sorted(f for f in os.listdir(logdir) if f.upper().endswith('.BIN')) if os.path.isdir(logdir) else []
    if bins:
        try:
            r = rf.parse_bin(os.path.join(logdir, bins[-1]))
            res['XKF1'] = [(x['TimeUS'], x['C'], x.get('VN', 0), x.get('VE', 0), x.get('VD', 0),
                            x.get('PN', 0), x.get('PE', 0), x.get('PD', 0)) for x in r['XKF1'] if 'TimeUS' in x]
            res['XKF4'] = [(x['TimeUS'], x['C'], x.get('SV', 0), x.get('SP', 0), x.get('SH', 0), x.get('SS', 0),
                            x.get('PI', 0)) for x in r['XKF4'] if x.get('C', 0) >= 100 and 'TimeUS' in x]
            if arm == 'off':
                res['GPS'] = [(x['TimeUS'], x.get('I', 0), x.get('Status', 0), x.get('Spd', 0), x.get('GCrs', 0),
                               x.get('VZ', 0)) for x in r['GPS'] if 'TimeUS' in x]
                res['MSG'] = [x.get('Message', b'') for x in r['MSG']][:40]
        except Exception as ex:
            res['parse_error'] = repr(ex)
    with open(dst + '.tmp', 'wb') as f:
        pickle.dump(res, f)
    os.rename(dst + '.tmp', dst)
    shutil.rmtree(d, ignore_errors=True)
    return idx, arm, 'rc=%d xkf4=%d' % (rc, len(res.get('XKF4', [])))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    logs = [l.strip() for l in open(LIST) if l.strip()]
    # AB_ARMS picks the arms, e.g. 'on' when the off arm is shared with another run
    jobs = [(i, log, arm) for i, log in enumerate(logs) for arm in os.environ.get('AB_ARMS', 'off on').split()]
    print(len(jobs), 'replays', flush=True)
    with concurrent.futures.ProcessPoolExecutor(JOBS) as ex:
        for res in ex.map(one, jobs):
            print('%04d %s %s' % res, flush=True)
