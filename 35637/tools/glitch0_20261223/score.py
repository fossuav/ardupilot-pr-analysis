"""Score each arm against full weight, per log, in the 10 s after a failing GPS sample.
settled: against GPS where it can be trusted, SAcc < SA and the IMU under 2 m/s2 for the last second
imu: against the IMU velocity, drift-corrected to the GPS over +-4 s, for events the IMU can be trusted in"""
import sys,os,glob,collections,pickle,numpy as np
from concurrent.futures import ProcessPoolExecutor as P
from scipy.ndimage import median_filter
import run
ARMS=['full','full8','sq','sq8','sq8bi','sqv8','sqp8','q8','lag8','r25','r25_8']
def ld(p,a):
    d,x=('ab25',{'r25':'full','r25_8':'full8'}[a]) if a.startswith('r25') else ('ab',a)
    f='%s/%s-%s.npz'%(d,run.key(p),x)
    return np.load(f,allow_pickle=True) if os.path.exists(f) else None
def ip(t,T,V): return np.stack([np.interp(t,T,V[:,j]) for j in range(V.shape[1])],1)
def imutruth(z,c,t):
    I=z['XIMU'];I=I[I[:,1]==c];G=z['XGPS'];G=G[G[:,1]==c]
    if len(I)<500 or len(G)<30: return None
    ti,k=np.unique(I[:,0]/1e3,return_index=True);vi=I[k][:,2:4];tg,k=np.unique(G[:,0]/1e3,return_index=True);vg=G[k][:,2:4]
    r=vg-ip(tg,ti,vi);n=max(3,int(8/np.median(np.diff(tg)))|1);d=np.stack([median_filter(r[:,j],size=n,mode='nearest') for j in(0,1)],1)
    return ip(t,ti,vi)+ip(t,tg,d)
def one(l):
    tree,p=l; z=ld(p,'full'); out=dict(path=p,tree=tree,cores=[])
    g=z['XG0'];g=g[(g[:,10]==0)&(((g[:,2]==0)&(g[:,9]==1))|((g[:,2]==1)&(g[:,9]==3)))];f=g[g[:,3]>=1]
    B=z['GPS'];B=B[(B[:,1]==0)&(B[:,2]>=3)] if len(z['GPS']) else np.zeros((0,8))
    V=z['VIBE'] if len(z['VIBE']) else np.zeros((0,6))
    for c in np.unique(f[:,1]).astype(int):
        e=f[f[:,1]==c]; te=np.unique(e[:,0]/1e6); X=z['XKF1'];X=X[X[:,1]==100+c]; t=X[:,0]/1e6
        if len(t)<50 or len(B)<30: continue
        G=z['XGPS'];G=G[G[:,1]==c]; tg=G[:,0]/1e3; I=z['XIMU'];I=I[I[:,1]==c]; ti=I[:,0]/1e3
        if len(ti)<500: continue
        # event windows: a failing sample to 10 s after it
        i=np.searchsorted(te,t,'right')-1; w=(i>=0)&(t-te[np.maximum(i,0)]<=10)
        spd=np.interp(t,B[:,0]/1e6,B[:,5]); w&=spd>1
        if w.sum()<20: continue
        # 1 s peak acceleration, from the IMU's horizontal velocity
        a=np.hypot(*(np.gradient(I[:,2:4],np.maximum(ti,0)+np.arange(len(ti))*1e-9,axis=0).T)); a=median_filter(a,5)
        cs=np.searchsorted(ti,t); pk=np.array([a[max(0,np.searchsorted(ti,x-1)):max(1,k)].max() if k>0 else 99 for x,k in zip(t[w],cs[w])])
        pka=np.full(len(t),99.);pka[w]=pk
        sa=np.interp(t,tg,G[:,5])
        gn=np.interp(t,tg,G[:,2]);ge=np.interp(t,tg,G[:,3]); st=w&(pka<2)&(sa<0.7)
        la0,lo0=B[0,3],B[0,4]; k=1 if abs(la0)<400 else 1e-7
        N=(B[:,3]-la0)*k*111319.5;E=(B[:,4]-lo0)*k*111319.5*np.cos(np.radians(la0*k)); tp=B[:,0]/1e6
        pn=np.interp(t+.15,tp,N);pe=np.interp(t+.15,tp,E)
        o=~w&(spd<8) if (~w&(spd<8)).sum()>50 else ~w
        if o.sum()<20: o=np.ones(len(t),bool)
        off=(np.median(X[o,5]-pn[o]),np.median(X[o,6]-pe[o]))
        # can the IMU be trusted: no clip, not flagged bad, and a second IMU agreeing
        cl=0
        if len(V):
            v=V[V[:,1]==c] if (V[:,1]==c).any() else V; cl=int(np.interp(min(te[-1]+1,t[-1]),v[:,0]/1e6,v[:,5])-np.interp(te[0]-1,v[:,0]/1e6,v[:,5]))
        bad=int((e[:,8]==1).sum()); dis=np.nan; J=z['XIMU'];J=J[J[:,1]==(1-c)] if c<2 else J[:0]
        if len(J)>500:
            tj=J[:,0]/1e3; q=te[(te>ti[0]+2)&(te>tj[0]+2)]
            if len(q): dis=float(np.median(np.hypot(*((ip(q,ti,I[:,2:4])-ip(q-2,ti,I[:,2:4]))-(ip(q,tj,J[:,2:4])-ip(q-2,tj,J[:,2:4]))).T)))
        tr=imutruth(z,c,t); z2=ld(p,'sq8'); tr2=imutruth(z2,c,t) if 'XIMU' in z2 else None; r=dict(c=c,n=len(te),nv=int((e[:,2]==0).sum()),np=int((e[:,2]==1).sum()),bad=bad,clip=cl,dis=dis,sa=float(np.median(e[:,5])),lag=float(np.median(np.hypot(e[:,6],e[:,7]))),st=int(st.sum()),w=int(w.sum()),arm={})
        for A in ARMS:
            y=ld(p,A)
            if y is None or 'XKF1' not in y: continue
            Y=y['XKF1'];Y=Y[Y[:,1]==100+c]
            if len(Y)<50: continue
            s=ip(t,Y[:,0]/1e6,Y[:,2:]); d={}
            ev=np.hypot(s[:,0]-gn,s[:,1]-ge); ep=np.hypot(s[:,3]-pn-off[0],s[:,4]-pe-off[1])
            rm=lambda q:float(np.sqrt(np.mean(q**2))) if len(q) else np.nan
            d['vset']=rm(ev[st]) if st.sum()>=10 else np.nan; d['pset']=rm(ep[st]) if st.sum()>=10 else np.nan; d['pmax']=float(ep[w].max()); d['vall']=rm(ev[w])
            d['vimu']=rm(np.hypot(s[w,0]-tr[w,0],s[w,1]-tr[w,1])) if tr is not None else np.nan
            d['vimu2']=rm(np.hypot(s[w,0]-tr2[w,0],s[w,1]-tr2[w,1])) if tr2 is not None else np.nan
            K=y['XKF4'];K=K[K[:,1]==100+c]; d['sv']=int((K[:,2]>=1).sum()); d['sp']=int((K[:,3]>=1).sum())
            # EKF check count, five phases, worst
            tk=K[:,0]/1e6; m=0
            for ph in(0,.04,.08):
                T=np.arange(max(te[0]-2,tk[0])+ph,min(te[-1]+12,tk[-1]),.1)
                if len(T)<5: continue
                sv,sp,sm=(np.interp(T,tk,K[:,j]) for j in(2,3,5)); al=.1/(.1+1/(2*np.pi*5)); vv,pp,n=sv[0],sp[0],0
                for j in range(len(T)):
                    vv+=al*(sv[j]-vv);pp+=al*(sp[j]-pp); ov=int(sm[j]>=1)+int(vv>=1); n=n+1 if ov>=2 or(pp>=1 and ov>=1) else max(0,n-1); m=max(m,n)
            d['fs']=m; r['arm'][A]=d
        out['cores'].append(r)
    return out
if __name__=='__main__':
    L=[tuple(l.rstrip('\n').split('\t')) for l in open('l.hit')]
    with P(14) as e: R=list(e.map(one,L,chunksize=2))
    pickle.dump(R,open('score.pkl','wb')); print(len(R),sum(len(r['cores']) for r in R))
