"""Shared loader for the replay A/B tables in ../README.md: loads each
full-rate replay (EKF core 100) and the baseline figures. Run from the
directory holding the full<N>/ and <variant>-<N>/ replay outputs.
"""
import numpy as np, sys
sys.argv=['x']
import ab as A
from pymavlink import mavutil
def load(path):
    m=mavutil.mavlink_connection(path); k1=[];k4=[];gps=[];q=[]
    while True:
        x=m.recv_match(type=['XKF1','XKF4','GPS','XKQ'])
        if x is None: break
        t=x.get_type()
        if t=='XKF1' and x.C==100: k1.append((x.TimeUS*1e-6,x.VN,x.VE,x.VD,x.PD))
        elif t=='XKF4' and x.C==100: k4.append((x.TimeUS*1e-6,x.SV,x.SP,x.SH,x.SS))
        elif t=='XKQ' and x.C==100: q.append((x.TimeUS*1e-6,x.Q1,x.Q2,x.Q3,x.Q4))
        elif t=='GPS' and getattr(x,'I',0)==0 and x.Status>=3:
            c=np.radians(x.GCrs); gps.append((x.TimeUS*1e-6,x.Spd*np.cos(c),x.Spd*np.sin(c),x.VZ))
    return np.array(k1),np.array(k4),np.array(gps),np.array(q)
logs=(29,30,31,32)
base={n:load(f'full{n}/logs/00000001.BIN') for n in logs}
segs={n:A.figures(base[n][0]) for n in logs}
def d(v,n): return f'full{n}' if v=='full' else f'{v}-{n}'
