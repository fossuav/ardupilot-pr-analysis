"""run.py OUT ARMS JOBS LIST...  Each LIST line: TREE<tab>PATH.  One npz per log and arm."""
import concurrent.futures as cf, hashlib, os, shutil, struct, subprocess, sys, tempfile, time
import numpy as np
sys.path.insert(0,os.environ['LOG_ANALYZE'])  # the log-analyze skill's directory, for replay_fleet.py
import replay_fleet as rf
rf.REPLAY_CORE_OFFSET=0
S=os.path.dirname(os.path.abspath(__file__))
HB={'sfd':256,'rp':16}
D=(1<<16)|(1<<17)|(1<<18)
ARMS={'full':(0,0),'full8':(0,1),'sq':(D,0),'sq8':(D,1),'sq8bi':(D|1<<19,1),'sqv8':(1<<16,1),'q8':(D|1<<20,1),'sqp8':(1<<17,1),'lag8':(1<<21,1)}
F={'XKF1':('TimeUS','C','VN','VE','VD','PN','PE','PD'),'XKF4':('TimeUS','C','SV','SP','SH','SM','PI')}
def opts(path):
    d=open(path,'rb').read(8<<20);i=d.find(b'EK3_OPTIONS\0')
    try: return int(struct.unpack_from('<f',d,i+16)[0]) if i>=0 else 0
    except Exception: return 0
def key(path): return hashlib.md5((path+str(os.path.getsize(path))).encode()).hexdigest()[:12]
def one(j):
    tree,path,arm,out=j; dst='%s/%s-%s.npz'%(out,key(path),arm)
    if os.path.exists(dst): return path,arm,'done'
    b,h=ARMS[arm]; o=(opts(path)&0xffff&~HB[tree])|b|(HB[tree] if h else 0)
    d=tempfile.mkdtemp(prefix='w',dir=out); t0=time.time(); txt=d+'/o.txt'
    try:
        with open(txt,'w') as f:
            rc=subprocess.run(['nice','-n','10',S+'/Replay.'+tree,'--force-ekf3','--parm','EK3_OPTIONS=%d'%o,'--parm','EK3_GLITCH_RAD=%s'%os.environ.get('G0_RAD','0'),path],cwd=d,stdout=f,stderr=subprocess.STDOUT,timeout=1500).returncode
    except subprocess.TimeoutExpired: rc=-9
    r={'XG0':[],'XGPS':[],'XIMU':[]}; msg=[]
    for l in open(txt,errors='replace'):
        k=l.split(',',1)[0]
        if k in r:
            if k!='XG0' and arm not in('full','sq8'): continue
            p=l.rstrip('\n').split(',')[1:]
            try:
                if k=='XG0': p[2]={'V':0,'P':1}[p[2]]
                r[k].append([float(x) for x in p])
            except Exception: pass
        elif 'EKF3' in l and len(msg)<4000: msg.append(l.strip()[:120])
    res={k:np.array(v) for k,v in r.items() if v and len({len(x) for x in v})==1}
    bins=sorted(x for x in os.listdir(d+'/logs') if x.upper().endswith('.BIN')) if os.path.isdir(d+'/logs') else []
    err=''
    if bins:
        try:
            rf.WANT=('XKF1','XKF4','XKF5')+(('GPS','MSG','VIBE','EV') if arm=='full' else ())
            q=rf.parse_bin(d+'/logs/'+bins[-1])
            for m,f in F.items():
                res[m]=np.array([[x.get(c,np.nan) for c in f] for x in q[m] if 'TimeUS' in x and (x.get('C',0)>=100)],dtype=float)
            if arm=='full':
                res['orig']=np.array([[x.get(c,np.nan) for c in F['XKF1']] for x in q['XKF1'] if 'TimeUS' in x and x.get('C',0)<100],dtype=float)
                res['GPS']=np.array([[x.get(c,np.nan) for c in('TimeUS','I','Status','Lat','Lng','Spd','GCrs','NSats')] for x in q['GPS'] if 'TimeUS' in x],dtype=float)
                res['VIBE']=np.array([[x.get(c,np.nan) for c in('TimeUS','IMU','VibeX','VibeY','VibeZ','Clip')] for x in q['VIBE'] if 'TimeUS' in x],dtype=float)
                res['EV']=np.array([[x['TimeUS'],x.get('Id',-1)] for x in q['EV'] if 'TimeUS' in x],dtype=float)
                res['MSG']=np.array([str(x.get('Message',b'')) for x in q['MSG']][:30])
        except Exception as e: err=repr(e)
    np.savez_compressed(dst+'.t.npz',rc=rc,err=err,opts=o,path=path,ekf=np.array(msg),**res); os.rename(dst+'.t.npz',dst); shutil.rmtree(d,ignore_errors=True)
    return path,arm,'rc=%d %s %.0fs xg0=%d'%(rc,err,time.time()-t0,len(res.get('XG0',[])))
if __name__=='__main__':
    out,arms,n=sys.argv[1],sys.argv[2].split(','),int(sys.argv[3]); os.makedirs(out,exist_ok=True)
    L=[tuple(l.rstrip('\n').split('\t')) for f in sys.argv[4:] for l in open(f) if l.strip()]
    L.sort(key=lambda x:-os.path.getsize(x[1])); J=[(t,p,a,out) for t,p in L for a in arms]
    with cf.ProcessPoolExecutor(n) as e:
        for i,r in enumerate(e.map(one,J)): print(i+1,len(J),*r,flush=True)
