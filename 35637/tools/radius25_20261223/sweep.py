import subprocess,os,tempfile,shutil,sys,numpy as np
from concurrent.futures import ThreadPoolExecutor as P
D=os.path.dirname(os.path.abspath(__file__)); HB={'rp':16,'sfd':256}
sys.path.insert(0,os.environ['G0_DIR']); import run
def go(tree,path,on,rad,scale,keep=('XB','XV','XGPS')):
    o=(run.opts(path)&0xffff&~HB[tree])|(HB[tree] if on else 0); d=tempfile.mkdtemp(dir=D)
    e=dict(os.environ,G25_SCALE=str(scale)); r={k:[] for k in keep}
    p=subprocess.Popen(['nice','-n','10',D+'/Replay.'+tree,'--force-ekf3','--parm','EK3_OPTIONS=%d'%o,'--parm','EK3_GLITCH_RAD=%s'%rad,path],cwd=d,env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
    for l in p.stdout:
        k=l.split(',',1)[0]
        if k in r:
            try: r[k].append([float(x) for x in l.split(',')[1:]])
            except ValueError: pass
    p.wait(); shutil.rmtree(d); return {k:np.array(v) for k,v in r.items()}
