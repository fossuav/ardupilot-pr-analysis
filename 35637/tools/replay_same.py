"""Replay logs through two Replays with EK3_OPTIONS=16 and compare every XKF1, XKF3 and XKF4 row of the replayed cores byte for byte."""
import concurrent.futures, os, random, struct, subprocess, sys, tempfile, shutil, glob, time
CONTROL = len(sys.argv) > 4
S, ROOT = os.environ['REPLAYS_DIR'], os.environ['LOGS_DIR']  # holds Replay_before and Replay_after; the logs
def rows(path):
    b = open(path, 'rb').read(); n = len(b); L = {0x80: 89}; names = {}; out = {}; i = 0; gps = 0
    while i+3 <= n:
        if b[i] != 0xA3 or b[i+1] != 0x95: i += 1; continue
        t = b[i+2]
        if t not in L: i += 3; continue
        ln = L[t]
        if i+ln > n: break
        if t == 0x80:
            ty, l = b[i+3], b[i+4]; L[ty] = l; nm = b[i+5:i+9].rstrip(b'\0').decode('latin1')
            if nm in ('XKF1', 'XKF3', 'XKF4'): names[ty] = nm
        elif t in names and b[i+11] >= 100:   # C follows TimeUS; replayed cores are 100 up
            out.setdefault(names[t], []).append(bytes(b[i+3:i+ln]))
        # a replayed message can be shorter than the log's own format says: look for the next header inside it
        if b[i+ln:i+ln+2] != b'\xa3\x95' and i+ln < n:
            j = b.find(b'\xa3\x95', i+3, i+ln+16)
            while j != -1 and b[j+2] not in L: j = b.find(b'\xa3\x95', j+2, i+ln+16)
            i = j if j != -1 else i+ln
        else: i += ln
    return out
def one(log):
    res = []
    for w, opt in (('after', 0), ('after', 16)) if CONTROL else (('before', 16), ('after', 16)):
        d = tempfile.mkdtemp(prefix='ab', dir=S)
        try:
            p = subprocess.run(['nice', '-n', '10', S+'/Replay_'+w, '--force-ekf3', '--parm', 'EK3_OPTIONS=%d' % opt, log], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=500)
            f = sorted(glob.glob(d+'/logs/*.BIN')); txt = p.stdout.decode('latin1')
            res.append((p.returncode, rows(f[-1]) if f else {}, [l for l in txt.splitlines() if 'yaw aligned to GPS' in l or 'lane switch' in l]))
        except subprocess.TimeoutExpired: res.append((-9, {}, []))
        finally: shutil.rmtree(d, ignore_errors=True)
    a, b = res; diff = {}
    for k in ('XKF1', 'XKF3', 'XKF4'):
        x, y = a[1].get(k, []), b[1].get(k, []); diff[k] = (len(x), sum(p != q for p, q in zip(x, y)) + abs(len(x)-len(y)))
    return log, a[0], b[0], diff, len(a[2]), len(b[2]), a[2] == b[2]
logs = [l for l in glob.glob(ROOT+'/**/*.bin', recursive=True) if 1e6 < os.path.getsize(l) < 60e6]
pl = sorted(l for l in logs if any(k in l for k in ('AutoAcro', 'VTOL', 'Plane', 'plane'))); rest = sorted(set(logs)-set(pl)); random.seed(35637)
pick = pl[:int(sys.argv[1])] + random.sample(rest, int(sys.argv[2])); t = time.time(); same = changed = empty = total = 0; per = [0, 0, 0]
print('logs', len(pick), 'aerobatic and plane', min(len(pl), int(sys.argv[1])), 'others', int(sys.argv[2]), flush=True)
with concurrent.futures.ThreadPoolExecutor(int(sys.argv[3])) as ex:
    for log, ra, rb, d, na, nb, msgs in ex.map(one, pick):
        tot = sum(v[0] for v in d.values()); ch = sum(v[1] for v in d.values())
        total += tot; per = [p+d[k][0] for p, k in zip(per, ('XKF1', 'XKF3', 'XKF4'))]
        if tot == 0: empty += 1
        elif ch == 0 and ra == rb and msgs: same += 1
        else:
            changed += 1
            if changed <= 6: print('CHANGED', log.replace(ROOT+'/', ''), ra, rb, d, 'msgs', na, nb, flush=True)
print('rows XKF1 %d XKF3 %d XKF4 %d;' % tuple(per), 'in all %d; identical %d, changed %d, no EKF3 rows %d in %.0f s' % (total, same, changed, empty, time.time()-t))
