import sys,time,os,re,json
os.environ["MAVLINK20"]="1"
from pymavlink import mavutil
HERE=os.path.dirname(os.path.abspath(__file__))
def conn(t=40):
    e=time.time()+t; err=None
    while time.time()<e:
        try:
            m=mavutil.mavlink_connection("COM29",baud=115200,source_system=255); f=time.time()+6
            while time.time()<f:
                m.mav.heartbeat_send(6,8,0,0,0); h=m.recv_match(type="HEARTBEAT",blocking=True,timeout=1)
                if h and h.autopilot==3:
                    m.target_system=h.get_srcSystem(); m.target_component=1
                    if h.base_mode&128: sys.exit("ARMED - stopping")
                    return m
            m.close(); err="open but no heartbeat"
        except SystemExit: raise
        except Exception as x: err=repr(x); time.sleep(1)
    sys.exit("no link: %s"%err)
def T(m): return m.target_system,1
def ver(m):
    m.mav.command_long_send(*T(m),512,0,148,0,0,0,0,0,0); t=time.time(); s=[]
    while time.time()-t<5:
        q=m.recv_match(type=["AUTOPILOT_VERSION","STATUSTEXT"],blocking=True,timeout=1)
        if q and q.get_type()=="AUTOPILOT_VERSION": print("fw",bytes(q.flight_custom_version).decode(errors="replace"),"board",q.board_version>>16)
        elif q: s.append(q.text)
    print(s)
def params(m):
    P={}; m.mav.param_request_list_send(*T(m)); last=time.time(); n=0
    while time.time()-last<3:
        q=m.recv_match(type="PARAM_VALUE",blocking=True,timeout=.5)
        if q: last=time.time(); n=q.param_count; P[q.param_id]=(q.param_value,q.param_type)
    have=len(P)
    return P,n
def pset(m,n,v):
    for _ in range(6):
        m.mav.param_set_send(*T(m),n.encode(),float(v),9); e=time.time()+1.2
        while time.time()<e:
            q=m.recv_match(type="PARAM_VALUE",blocking=True,timeout=.4)
            if q and q.param_id==n and abs(q.param_value-v)<1e-6*max(1,abs(v)): return
    sys.exit("set failed "+n)
def reboot(m): m.mav.command_long_send(*T(m),246,0,1,0,0,0,0,0,0); time.sleep(.5); m.close(); time.sleep(6)
def ftp(m):
    from pymavlink import mavftp
    return mavftp.MAVFTP(m,m.target_system,1)
