import os,re,sys,collections,pickle
from multiprocessing import Pool
L=[l.strip() for l in open('logs.txt')]
def load(k):
    V=collections.defaultdict(list);E=[];R=[];M=[];P={};S=[];A=[];end=0
    for l in open('out/%04d.txt'%(k+1)):
        p=l.split(None,2) if l[0]=='M' else l.split()
        try:
            if l[0]=='V': V[int(float(p[2]))].append((float(p[1]),int(float(p[3])),float(p[4]),float(p[5]),float(p[6])))
            elif l[0]=='E': E.append((float(p[1]),int(float(p[2]))))
            elif l[0]=='R': R.append((float(p[1]),int(float(p[2])),int(float(p[3]))))
            elif l[0]=='M': M.append((float(p[1]),p[2].strip()))
            elif l[0]=='S': S.append((float(p[1]),float(p[2])))
            elif l[0]=='A': A.append((float(p[1]),int(float(p[2]))))
            elif l[0]=='P': P[p[1]]=float(p[2])
            elif l[0]=='Z': end=float(p[1])
        except (ValueError,IndexError): pass
    return V,E,R,M,P,S,A,end
def flights(E,S,A,end):
    "airborne spells: NOT_LANDED to LAND_COMPLETE or disarm on a copter, isFlying on others"
    out=[];t0=None
    for t,i in E:
        if i==28 and t0 is None: t0=t
        elif i in(18,11) and t0 is not None: out.append((t0,t)); t0=None
    if t0 is not None: out.append((t0,end))
    if not out and S:
        for t,f in S:
            if f and t0 is None: t0=t
            elif not f and t0 is not None: out.append((t0,t)); t0=None
        if t0 is not None: out.append((t0,end))
    return out
def one(k):
    V,E,R,M,P,S,A,end=load(k)
    fl=flights(E,S,A,end); res=[]
    for a,b in fl:
        if b-a<5: continue
        for imu,v in V.items():
            # clips in each 0.1 s bin since take-off
            w=[x for x in v if a-0.2<=x[0]<=b]
            if len(w)<10: continue
            inc=[(w[i][0]-a,(w[i][1]-w[i-1][1])) for i in range(1,len(w)) if w[i][1]>=w[i-1][1]]
            dt=(w[-1][0]-w[0][0])/(len(w)-1)
            vz=sorted(x[4] for x in w)
            res.append(dict(k=k,imu=imu,a=a,b=b,dt=dt,inc=[x for x in inc if x[1]>0],vz95=vz[int(.95*len(vz))]))
    return k,res,R,[m for m in M if re.search(r'EKF|[Vv]ib|[Cc]rash|[Ll]ane|Copter|Plane|Rover|Glitch',m[1])],P,len(fl)
if __name__=='__main__':
    with Pool(12) as p: r=p.map(one,range(len(L)),chunksize=8)
    pickle.dump((L,r),open('an.pkl','wb'))
    rows=[x for q in r for x in q[1]]
    fl={(x['k'],x['a']) for x in rows}; print('logs with a flight',len({x['k'] for x in rows}),'flights',len(fl),'hours %.1f'%(sum(b-a for (a,b) in {(x['a'],x['b']) for x in rows})/3600))
    dts=sorted(x['dt'] for x in rows); print('VIBE interval p5/p50/p95',[round(dts[int(len(dts)*q)],3) for q in(.05,.5,.95)])
    c={(x['k'],x['a']) for x in rows if x['inc']}; print('flights with any clip',len(c))
    # per flight-IMU: number of distinct seconds with a clip, longest run of consecutive seconds
    def secs(x): return sorted({int(t) for t,_ in x['inc']})
    def run(s):
        m=n=0;p=None
        for i in s:
            n=n+1 if p is not None and i==p+1 else 1
            m=max(m,n);p=i
        return m
    h=collections.Counter(); 
    for key in c: 
        h[max(run(secs(x)) for x in rows if (x['k'],x['a'])==key)]+=1
    print('flights by longest run of consecutive seconds with a clip:',sorted(h.items()))
    per=sorted(sum(n for _,n in x['inc'] if 1)/1 for x in rows if x['inc']); print('clips per flight-IMU p10/50/90/max',[per[int(len(per)*q)] for q in(.1,.5,.9)],per[-1])
