import pickle,numpy as np,sys
R=pickle.load(open(sys.argv[1] if len(sys.argv)>1 else 'corp.pkl','rb')); K=sorted({j[1] for j in R}); tree={j[1]:j[0] for j in R}
arms=sorted({j[2] for j in R}); g=lambda p,o:R[(tree[p],p,o,1)]
print('logs',len(K),'cores',sum(len(g(p,0)) for p in K))
for o in arms:
    c=[x for p in K for x in g(p,o).values()]
    print('option',o,'| cores bad IMU ever',sum(len(x['on'])>0 for x in c),'onsets',sum(len(x['on']) for x in c),'| lockouts >=3 s',sum(len(x['L']) for x in c),'cores',sum(len(x['L'])>0 for x in c),'seconds %.0f'%sum(b-a for x in c for a,b in x['L']),'| refused',sum(x['ref'] for x in c))
# each onset with it off: does the on arm have one within 3 s, and the reverse
def match(A,B): return [(t,any(abs(B-t)<=3)) for t in A]
for q in arms[1:]:
  for a,b,n in((0,q,'off onsets the option loses'),(q,0,'onsets only with the option')):
    T=[(p,c,t) for p in K for c in g(p,0) if c in g(p,q) for t,m in match(g(p,a)[c]['on'],g(p,b)[c]['on']) if not m]
    # velocity error over the next 10 s, both arms
    out=[]
    for p,c,t in T:
        e=[]
        for o in(0,q):
            x=g(p,o)[c]; w=(x['t']>=t)&(x['t']<=t+10); e.append(np.sqrt((x['ev'][w]**2).mean()) if w.any() else np.nan)
        lk=[any(s-1<=t+5 and e_>=t for s,e_ in g(p,o)[c]['L']) for o in(0,q)]
        out.append((p[-44:],c,round(t,1),*np.round(e,1),*lk))
    d=np.array([o[4]-o[3] for o in out]) if out else np.zeros(0)
    print('\n',q,n,len(T),'on',len({x[0] for x in T}),'logs; next 10 s: option worse by >2 m/s',(d>2).sum(),'better',(d<-2).sum(),'; locked out off',sum(o[5] for o in out),'on',sum(o[6] for o in out))
    for o in sorted(out,key=lambda o:-(o[4]-o[3]))[:12]: print('   ',*o)
