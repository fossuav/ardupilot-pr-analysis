# the firmware's rule over whole ARMED periods (not just airborne), at ten phases of the 1Hz check
import os,pickle,collections,sys
from multiprocessing import Pool
from an import load,flights
L,r=pickle.load(open('an.pkl','rb')); rate=pickle.load(open('rate3.pkl','rb'))
def spans(E,A,end):
    out=[];t0=None
    ev=[(t,s==1) for t,s in A] if A else [(t,i in(10,15)) for t,i in E if i in(10,11,15,16)]
    for t,on in ev:
        if on and t0 is None: t0=t
        elif not on and t0 is not None: out.append((t0,t)); t0=None
    if t0 is not None: out.append((t0,end))
    return out
def spans2(E,A,end,fl,t00):
    # a log that starts on arming has no arm event: it is armed from its start to the first disarm
    ev=sorted([(t,s==1) for t,s in A] if A else [(t,i in(10,15)) for t,i in E if i in(10,11,15,16)])
    sp=spans(E,A,end)
    if ev and not ev[0][1]: sp=[(t00,ev[0][0])]+sp
    elif not ev and fl: sp=[(t00,end)]
    return sp
def one(k):
    V,E,R,M,P,S,A,end=load(k)
    fl=flights(E,S,A,end); t00=min([v[0][0] for v in V.values()] or [0]); sp=spans2(E,A,end,fl,t00)
    res=[];norate=0
    for a,b in sp:
        for imu,v in V.items():
            w=[x for x in v if a-2<=x[0]<=b+.2]
            if len(w)<10 or w[-1][1]==w[0][1]: continue
            R_=rate.get((k,imu))
            if R_ is None: norate+=1; R_=1000.
            for ph in range(10):
                t=int(a)-1+ph/10.; j=0; last=None; s=0; fires=[]
                while t<=b:
                    while j+1<len(w) and w[j+1][0]<=t: j+=1
                    c=w[j][1] if w[j][0]<=t else None
                    if c is not None:
                        d=(c-last) if last is not None else 0
                        last=c
                        if t<a or d<=.01*R_ : s=0
                        else:
                            s=min(s+1,3)
                            if s>=3: fires.append(t)
                    t+=1
                res.append((k,a,b,imu,ph,fires))
    return k,res,sp,fl,norate,R,M
if __name__=='__main__':
    with Pool(8) as p: q=p.map(one,range(len(L)),chunksize=8)
    pickle.dump(q,open('arm.pkl','wb'))
    n=sum(len(x[2]) for x in q); h=sum(b-a for x in q for a,b in x[2])/3600
    print('armed periods %d, %.1f h, logs with one %d; clipping IMU-periods with no rate %d'%(n,h,sum(1 for x in q if x[2]),sum(x[4] for x in q)))
    for ph in range(10):
        print('phase %.1f: armed periods warned %d'%(ph/10,len({(y[0],y[1]) for x in q for y in x[1] if y[4]==ph and y[5]})))
