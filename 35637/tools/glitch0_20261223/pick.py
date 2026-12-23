import numpy as np,glob,sys,collections
from concurrent.futures import ProcessPoolExecutor as P
def one(f):
    z=np.load(f,allow_pickle=True); p=str(z['path']); tree='rp' if '/extra/rp/' in p else 'sfd'
    r=dict(path=p,tree=tree,rc=int(z['rc']),err=str(z['err']),n=len(z['XKF4']) if 'XKF4' in z else 0,v=0,p=0,bi=0,resc=0)
    if 'XG0' in z and len(z['XG0']):
        g=z['XG0'];g=g[g[:,10]==0]
        ok=((g[:,2]==0)&(g[:,9]==1))|((g[:,2]==1)&(g[:,9]==3)); g=g[ok]; f=g[g[:,3]>=1]
        r.update(v=int((f[:,2]==0).sum()),p=int((f[:,2]==1).sum()),bi=int((f[:,8]==1).sum()))
    return r
if __name__=='__main__':
    with P(12) as e: R=list(e.map(one,glob.glob('ab/*-full.npz')))
    print(len(R),'logs; no XKF4',sum(r['n']==0 for r in R),'rc',collections.Counter(r['rc'] for r in R))
    A=[r for r in R if r['v'] or r['p']]
    print('with a failing GPS sample while GPS aiding:',len(A),'rp:',sum(r['tree']=='rp' for r in A),'vel fails',sum(r['v'] for r in A),'pos fails',sum(r['p'] for r in A),'while IMU flagged bad',sum(r['bi'] for r in A))
    open('l.hit','w').write(''.join('%s\t%s\n'%(r['tree'],r['path']) for r in A))
    for r in sorted(A,key=lambda r:-r['v']-r['p'])[:12]: print(r['v'],r['p'],r['bi'],r['path'].split('replay-cache/')[-1].split('/g0/')[-1])
