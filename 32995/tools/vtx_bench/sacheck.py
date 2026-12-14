import sys, vtx, time
from pymavlink import mavftp, mavutil
MAV=mavutil.mavlink
tag=sys.argv[1]
m=vtx.connect()
m.mav.command_long_send(m.target_system,m.target_component,MAV.MAV_CMD_REQUEST_MESSAGE,0,MAV.MAVLINK_MSG_ID_AUTOPILOT_VERSION,0,0,0,0,0,0)
av=m.recv_match(type='AUTOPILOT_VERSION',blocking=True,timeout=5)
st=m.recv_match(type='SYSTEM_TIME',blocking=True,timeout=5)
print('git', bytes(av.flight_custom_version).decode(errors='replace') if av else None, 'uptime', st.time_boot_ms/1000 if st else None)
ftp=mavftp.MAVFTP(m, m.target_system, m.target_component)
for f in ('threads','uarts'):
    ftp.cmd_get(['@SYS/%s.txt'%f, '%s-%s.txt'%(f,tag)]); ftp.process_ftp_reply('OpenFileRO', timeout=10)
print([l.strip() for l in open('threads-%s.txt'%tag) if 'Smart' in l] or 'no SmartAudio thread')
print([l.strip() for l in open('uarts-%s.txt'%tag) if 'SERIAL4' in l])
for n in ('SERIAL4_PROTOCOL','VTX_ENABLE','VTX_BAND','VTX_CHANNEL','VTX_FREQ','VTX_POWER'):
    p=vtx.get_param(m,n); print(n, p.param_value if p else None)
