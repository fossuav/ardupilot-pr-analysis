"""SITL plane on a catapult with its compasses 90 degrees out: what does the in-flight yaw check do?
usage: launch.py BINARY OPTIONS SACC RUNDIR"""
import os, subprocess, sys, time, glob, math
WT = os.environ['AP_WORKTREE']  # a checkout built for SITL
sys.path.insert(0, WT+'/modules/mavlink')
from pymavlink import mavutil, DFReader
binary, opt, sacc, rd = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), os.path.abspath(sys.argv[4])
orient = int(os.environ.get('MAG_ORIENT', '2'))
os.makedirs(rd, exist_ok=True)
open(rd+'/x.parm', 'w').write('\n'.join(['SIM_MAG1_ORIENT %d' % orient, 'SIM_MAG2_ORIENT %d' % orient, 'SIM_MAG3_ORIENT %d' % orient, 'EK3_OPTIONS %d' % opt,
    'LOG_DISARMED 1', 'LOG_REPLAY 1', 'EK3_ENABLE 1', 'AHRS_EKF_TYPE 3', 'SERVO7_FUNCTION 0', 'COMPASS_USE 1', 'FS_LONG_ACTN 0', 'FS_SHORT_ACTN 3'])+'\n')
p = subprocess.Popen([binary, '--model', 'plane-catapult', '--speedup', '4', '-w', '--defaults', WT+'/Tools/autotest/models/plane.parm,'+rd+'/x.parm'],
                     cwd=rd, stdout=open(rd+'/sitl.log', 'w'), stderr=subprocess.STDOUT)
msgs = []
try:
    time.sleep(2); m = mavutil.mavlink_connection('tcp:127.0.0.1:5760', source_system=250, retries=50); m.wait_heartbeat(timeout=30)
    m.mav.request_data_stream_send(1, 1, 0, 10, 1)
    def pump(secs, until=None):
        t = time.time()+secs
        while time.time() < t:
            x = m.recv_match(blocking=True, timeout=0.3)
            if x is None: continue
            if x.get_type() == 'STATUSTEXT': msgs.append(x.text)
            if until and until(x): return x
    def setp(n, v):
        for _ in range(5):
            m.mav.param_set_send(1, 1, n.encode(), v, mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
            r = m.recv_match(type='PARAM_VALUE', blocking=True, timeout=2)
            if r is not None and r.param_id == n: return
        raise RuntimeError(n)
    pump(40, lambda x: sum('is using GPS' in s for s in msgs) >= 1); pump(3)
    m.set_mode('FBWA'); pump(0.5)
    for _ in range(6):
        m.mav.command_long_send(1, 1, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 21196, 0, 0, 0, 0, 0)
        if pump(1.5, lambda x: x.get_type() == 'HEARTBEAT' and x.base_mode & 128): break
    # the receiver's accuracy drops as it launches, then the throw with full throttle held
    setp('SIM_GPS1_VERR_X', sacc*math.sqrt(0.5)); setp('SIM_GPS1_VERR_Y', sacc*math.sqrt(0.5)); msgs.append('== THROW')
    m.mav.command_long_send(1, 1, mavutil.mavlink.MAV_CMD_DO_SET_SERVO, 0, 7, 2000, 0, 0, 0, 0, 0)
    t = time.time()+6
    while time.time() < t:
        m.mav.rc_channels_override_send(1, 1, 1500, 1600, 2000, 1500, 65535, 65535, 65535, 65535); pump(0.1)
finally:
    p.terminate(); p.wait(10)
log = sorted(glob.glob(rd+'/logs/*.BIN'))[-1]; d = DFReader.DFReader_binary(log); sim = None; rows = []; ev = []; t0 = None; sv = {}
while True:
    x = d.recv_match(type=['SIM', 'XKF1', 'XKF4', 'MSG', 'GPA', 'GPS'])
    if x is None: break
    s = x.TimeUS*1e-6; t = x.get_type()
    if t == 'SIM': sim = x.Yaw
    elif t == 'GPS' and x.I == 0 and t0 is None and x.Spd > 8: t0 = s
    elif t == 'MSG' and ('yaw' in x.Message or 'EKF' in x.Message) and t0: ev.append('%.1f %s' % (s-t0, x.Message))
    elif t == 'XKF4' and x.C == 0: sv[round(s, 2)] = x.SV
    elif t == 'XKF1' and x.C == 0 and sim is not None: rows.append((s, abs((x.Yaw-sim+180) % 360-180)))
if t0 is None: print(os.path.basename(rd), 'never launched', msgs[-6:]); sys.exit()
def err(a, b):
    v = [e for s, e in rows if a <= s-t0 < b]; return '%.0f' % (sum(v)/len(v)) if v else '-'
svp = [v for s, v in sv.items() if 0 <= s-t0 < 4]
print('%-28s yaw error before launch %s | +2..3s %s | +5..8s %s | +12..18s %s deg | SV peak %.2f | %s' % (os.path.basename(rd), err(-5, -1), err(2, 3), err(5, 8), err(12, 18), max(svp or [0]), '; '.join(ev[:4])))
