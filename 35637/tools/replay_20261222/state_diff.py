#!/usr/bin/env python3
"""Largest difference in EKF velocity and position between two logs' cores,
over the XKF1 rows they share.

usage: state_diff.py A.BIN COREA B.BIN COREB LABEL
Replay's re-run core 0 is C == 100.
"""
import sys,math
from pymavlink import mavutil
def rd(f,c):
    m=mavutil.mavlink_connection(f); d={}
    while True:
        r=m.recv_match(type='XKF1')
        if r is None: return d
        if r.C==c: d[r.TimeUS]=(r.VN,r.VE,r.VD,r.PN,r.PE,r.PD)
a=rd(sys.argv[1],int(sys.argv[2])); b=rd(sys.argv[3],int(sys.argv[4])); k=sorted(set(a)&set(b))
v=max((math.dist(a[t][:3],b[t][:3]),t*1e-6) for t in k); p=max((math.dist(a[t][3:],b[t][3:]),t*1e-6) for t in k)
print(sys.argv[5],'n',len(k),'max dV %.5f m/s at %.1f, max dP %.5f m at %.1f'%(v+p))
