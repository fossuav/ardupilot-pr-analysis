from sweep import *
from concurrent.futures import ProcessPoolExecutor as PP, as_completed
import hashlib
import pickle,time
def go2(tree,path,o,scale,exe):
    d=tempfile.mkdtemp(dir=D); q=(run.opts(path)&0xffff&~HB[tree])|(HB[tree] if o else 0)|(o&~1)
    # grep drops the 50 Hz lines before Python sees them; the replayed log goes with the directory
    subprocess.run('nice -n 10 "$0" --force-ekf3 --parm EK3_OPTIONS=%d --parm EK3_GLITCH_RAD=25 "$1" 2>&1 | grep -aE "^X[BV]," > o.txt'%q,shell=True,executable=None,cwd=d,env=dict(os.environ,G25_SCALE=str(scale)),close_fds=True) if False else subprocess.run(['bash','-c','nice -n 10 "$1" --force-ekf3 --parm EK3_OPTIONS=%d --parm EK3_GLITCH_RAD=25 "$2" 2>&1 | grep -aE "^X[BV]," > o.txt'%q,'x',exe+'.'+tree,path],cwd=d,env=dict(os.environ,G25_SCALE=str(scale)))
    r={'XB':[],'XV':[]}
    for l in open(d+'/o.txt',errors='replace'):
        k,*f=l.rstrip().split(',')
        try: r[k].append([float(x) for x in f])
        except (ValueError,KeyError): pass
    shutil.rmtree(d); n={'XB':8,'XV':19}
    return {k:np.array([x for x in v if len(x)==n[k]]).reshape(-1,n[k]) for k,v in r.items()}
def one(j):
    t,p,o,s=j; f=D+'/c/'+hashlib.md5(repr(j).encode()).hexdigest()+'.pkl'
    if os.path.exists(f): return pickle.load(open(f,'rb'))
    r=go2(t,p,o,s,D+('/ReplayM' if o>1 else '/Replay')); out={}
    V,B=r['XV'],r['XB']
    if len(V)<5: V=V[:0]
    for c in np.unique(V[:,1]):
        v=V[V[:,1]==c]; b=B[B[:,1]==c] if len(B) else np.zeros((0,8)); t=v[:,0]/1e6
        on=b[1:][(b[1:,7]==1)&(b[:-1,7]==0),0]/1e6 if len(b)>1 else np.zeros(0)
        ref=(v[:,10]>=1)&(v[:,18]==0) if False else (v[:,9]>=1)&(v[:,18]==0)
        # lockouts: velocity refused without a pass for 3 s or more
        L=[];i=0
        while i<len(ref):
            if ref[i]:
                k=i
                while k+1<len(ref) and ref[k+1] and t[k+1]-t[k]<1.5: k+=1
                if t[k]-t[i]>=3: L.append((t[i],t[k]))
                i=k+1
            else: i+=1
        ev=np.hypot(v[:,2]-v[:,5],v[:,3]-v[:,6])
        out[int(c)]=dict(on=on,L=L,ref=int(ref.sum()),n=len(v),resc=int(((v[:,9]<1)&(v[:,10]>=1)).sum()),t=t,ev=ev,b=b[:,[0,2,3,4,5,6,7]])
    pickle.dump((j,out),open(f+'.t','wb')); os.rename(f+'.t',f)
    return j,out
if __name__=='__main__':
    dd=set(); exec(open(os.environ['G0_DIR']+'/dd.py').read().split("R=pickle")[0].replace("('l.rp','l.sfd')","(os.environ['G0_DIR']+'/l.rp',os.environ['G0_DIR']+'/l.sfd')")); 
    H=[tuple(l.rstrip('\n').split('\t')) for l in open(os.environ['G0_DIR']+'/l.hit')]; H=[h for h in H if h[1] not in dup]
    J=[(t,p,o,1) for t,p in H for o in(0,1,1|1<<23)]; t0=time.time()
    J.sort(key=lambda j:-os.path.getsize(j[1]))
    os.makedirs(D+'/c',exist_ok=True); n=int(sys.argv[1]); lim=float(sys.argv[2]); R={}
    e=PP(n); F=[e.submit(one,j) for j in J]
    try:
        for f in as_completed(F,timeout=lim): j,o=f.result(); R[j]=o
    except TimeoutError: [f.cancel() for f in F]
    e.shutdown(wait=True)
    for f in F:
        if f.done() and not f.cancelled(): j,o=f.result(); R[j]=o
    print(len(R),'of',len(J),'%.0f s'%(time.time()-t0))
    if len(R)==len(J): pickle.dump(R,open(D+'/corp.pkl','wb'))
