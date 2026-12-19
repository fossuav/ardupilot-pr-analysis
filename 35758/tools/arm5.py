# same as arm.py for other limits: armed periods warned, min/median/max over the ten phases, and aerobatic ones
import pickle,collections,statistics as st
from multiprocessing import Pool
from an import load
L,r=pickle.load(open('an.pkl','rb')); msg={x[0]:x[3] for x in r}; rate=pickle.load(open('rate3.pkl','rb')); q=pickle.load(open('arm.pkl','rb')); SP={x[0]:x[2] for x in q}; HAS={(x[0],y[1],y[3]) for x in q for y in x[1]}
aer=lambda k:any('AutoAcro' in m[1] for m in msg[k]) or 'acro' in L[k].lower()
C=[(f,m) for f in(.005,.01,.02) for m in(3,4,5)]
def one(k):
    V=load(k)[0]; out=[]
    for a,b in SP[k]:
        for imu,v in V.items():
            if (k,a,imu) not in HAS: continue
            w=[x for x in v if a-2<=x[0]<=b+.2]; R=rate.get((k,imu),1000.)
            for ph in range(10):
                t=int(a)-1+ph/10.; j=0; last=None; S={c:0 for c in C}
                while t<=b:
                    while j+1<len(w) and w[j+1][0]<=t: j+=1
                    if w[j][0]<=t:
                        d=(w[j][1]-last) if last is not None else 0; last=w[j][1]
                        for c in C:
                            S[c]=S[c]+1 if t>=a and d>c[0]*R else 0
                            if S[c]==c[1]: out.append((c,ph,k,a))
                    t+=1
    return out
if __name__=='__main__':
    with Pool(8) as p: o=[y for x in p.map(one,range(len(L)),chunksize=8) for y in x]
    pickle.dump(o,open('arm5.pkl','wb')); D=collections.defaultdict(set)
    for c,ph,k,a in o: D[c,ph].add((k,a))
    for c in C:
        n=sorted(len(D[c,p]) for p in range(10)); ac=sorted(sum(aer(k) for k,_ in D[c,p]) for p in range(10))
        print('%.1f%% for %d checks: warned %d-%d, median %g; aerobatic %d-%d, median %g'%(c[0]*100,c[1],n[0],n[-1],st.median(n),ac[0],ac[-1],st.median(ac)))
