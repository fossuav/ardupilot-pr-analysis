import os,sys,subprocess,time,math,shutil,numpy as np
os.environ['MAVLINK20']='1'
from pymavlink import mavutil
D=os.path.dirname(os.path.abspath(__file__))
# scenario: (reported speed accuracy, parameters set at the fault, how long)
SC={'clean':(.5,{}),'poor':(.5,{'SIM_GPS1_VERR_X':2,'SIM_GPS1_VERR_Y':2,'SIM_GPS1_VERR_Z':2}),
 'pos55m':(1.5,{'SIM_GPS1_GLTCH_X':.0005}),'vel5':(1.5,{'SIM_GPS1_GLTV_X':5,'SIM_GPS1_GLTV_Z':3}),
 'velz5':(1.5,{'SIM_GPS1_GLTV_Z':5}),'velz-5':(1.5,{'SIM_GPS1_GLTV_Z':-5}),
 'clean15':(1.5,{}),'climb':(.5,{}),'climb15':(1.5,{}),'climbpos':(1.5,{'SIM_GPS1_GLTCH_X':.0005}),'climbvz5':(1.5,{'SIM_GPS1_GLTV_Z':5}),'climbvz-5':(1.5,{'SIM_GPS1_GLTV_Z':-5}),'z1':(1.5,{'SIM_ACC1_BIAS_Z':1}),'z1.5':(1.5,{'SIM_ACC1_BIAS_Z':1.5}),'z2':(1.5,{'SIM_ACC1_BIAS_Z':2}),'z1pos':(1.5,{'SIM_ACC1_BIAS_Z':1}),'z1.5pos':(1.5,{'SIM_ACC1_BIAS_Z':1.5}),'z2pos':(1.5,{'SIM_ACC1_BIAS_Z':2}),'imuz3':(1.5,{'SIM_ACC1_BIAS_Z':3}),'imuz-3':(1.5,{'SIM_ACC1_BIAS_Z':-3}),'imuz-6':(1.5,{'SIM_ACC1_BIAS_Z':-6}),'imux6':(1.5,{'SIM_ACC1_BIAS_X':6})}
ARM={'off':(0,0),'head':(16,0),'new':(16,1)}
def fly(sc,arm,rep,inst):
    d='%s/r/%s-%s-%d'%(D,sc,arm,rep); shutil.rmtree(d,ignore_errors=True); os.makedirs(d); acc,F=SC[sc]; opt,new=ARM[arm]
    env=dict(os.environ,G25_SACC=str(acc)); env.pop('G25_NEW',None)
    if new: env['G25_NEW']='1'
    open(d+'/x.parm','w').write('EK3_OPTIONS %d\nEK3_IMU_MASK 1\nEK3_GLITCH_RAD 25\nSIM_GPS1_LAG_MS 300\nSIM_SPEEDUP 10\nLOG_DISARMED 0\nFS_EKF_THRESH 0\nATC_ANGLE_MAX 50\nFENCE_ENABLE 0\nFS_GCS_ENABLE 0\n'%opt)
    p=subprocess.Popen(['nice',D+'/arducopter','--model','quad','--speedup','10','-I%d'%inst,'--defaults',D+'/copter.parm,'+d+'/x.parm','-w'],cwd=d,env=env,stdout=open(d+'/o','w'),stderr=subprocess.STDOUT)
    born=time.time()
    try:
        for _ in range(60):
            if p.poll() is not None: raise RuntimeError('sitl exited at start')
            try: m=mavutil.mavlink_connection('tcp:127.0.0.1:%d'%(5760+10*inst),source_system=255,retries=1); break
            except Exception: time.sleep(.3)
        m.wait_heartbeat(timeout=30); T=[0.]; msgs=[]; rc=[1500,1500,1000,1500]
        m.mav.request_data_stream_send(1,1,mavutil.mavlink.MAV_DATA_STREAM_ALL,10,1)
        last=[0]
        def pump(cond,lim):
            t0=T[0]; w=time.time()
            while T[0]-t0<lim and time.time()-w<60:
                if T[0]-last[0]>.15 or T[0]<last[0]: m.mav.rc_channels_override_send(1,1,*rc,1500,1500,1500,1500); last[0]=T[0]
                if p.poll() is not None: raise RuntimeError('sitl exited')
                if time.time()-born>90: raise RuntimeError('over 90 s')
                x=m.recv_match(blocking=True,timeout=1)
                if x is None: continue
                k=x.get_type()
                if k=='ATTITUDE': T[0]=x.time_boot_ms/1e3
                if k=='STATUSTEXT': msgs.append((T[0],x.text))
                if cond and cond(x): return True
            return False
        def setp(n,v):
            for _ in range(8):
                m.mav.param_set_send(1,1,n.encode(),v,9)
                if pump(lambda x:x.get_type()=='PARAM_VALUE' and x.param_id==n,1): return
            raise RuntimeError(n)
        ok=lambda x:x.get_type()=='EKF_STATUS_REPORT' and x.flags&0x10 and x.flags&8
        pump(ok,90); pump(None,8); m.set_mode('ALT_HOLD'); armed=False
        for _ in range(30):
            m.arducopter_arm()
            if pump(lambda x:x.get_type()=='HEARTBEAT' and x.get_srcComponent()==1 and x.base_mode&128,2): armed=True; break
        if not armed: raise RuntimeError('no arm '+str(msgs[-3:]))
        rc[2]=2000; pump(lambda x:x.get_type()=='GLOBAL_POSITION_INT' and x.relative_alt>60000,60); rc[2]=1500; pump(None,4)
        t0=T[0]; on=False; off=False; g2=False; mark={}
        while T[0]-t0<45:
            e=T[0]-t0; rc[0]=2000 if (e%3.2)<1.6 else 1000
            if sc.startswith('climb'): rc[2]=2000 if (e%6)<3 else 1000
            if e>10 and not on:
                mark['on']=T[0]; [setp(k,v) for k,v in F.items()]; on=True
            if sc.endswith('pos') and sc[0]=='z' and e>15 and not g2: setp('SIM_GPS1_GLTCH_X',.0005); g2=True
            if e>20 and not off:
                [setp(k,0) for k in list(F)+(['SIM_GPS1_GLTCH_X'] if g2 else [])]; off=True; mark['off']=T[0]
            pump(None,.2)
        rc[0]=1500
    except Exception as e: return sc,arm,rep,'FAILED %r %s'%(e,open(d+'/o',errors='replace').read()[-160:].replace(chr(10),' | '))
    finally:
        p.terminate(); 
        try: p.wait(10)
        except Exception: p.kill()
    return (sc,arm,rep)+score(d,mark,t0,msgs)
def score(d,mark,t0,msgs):
    B=np.array([[float(q) for q in l.split(',')[1:]] for l in open(d+'/o',errors='replace') if l.startswith('XB,') and l.count(',')==8])
    B=B[(B[:,0]/1e6>t0)&(B[:,0]/1e6<t0+45)]; b=B[:,6]==1; n=np.where(b[1:]&~b[:-1])[0]+1; o0=B[n,0]/1e6-mark['on']
    f=[d+'/logs/'+x for x in sorted(os.listdir(d+'/logs')) if x.endswith('.BIN')][-1]; r=mavutil.mavlink_connection(f); X=[];S=[]
    while True:
        x=r.recv_match(type=['XKF1','SIM2'])
        if x is None: break
        if x.get_type()=='XKF1':
            if x.C==0: X.append((x.TimeUS/1e6,x.VN,x.VE,x.VD,x.PN,x.PE,x.PD))
        else: S.append((x.TimeUS/1e6,x.VN,x.VE,x.VD,x.PN,x.PE,x.PD))
    X,S=np.array(X),np.array(S); s=np.stack([np.interp(X[:,0],S[:,0],S[:,j]) for j in range(1,7)],1); e=X[:,1:]-s; w0=(X[:,0]>t0-3)&(X[:,0]<t0); e[:,3:]-=np.median(e[w0][:,3:],0)
    w=(X[:,0]>mark['on'])&(X[:,0]<t0+44); hv,hp,z=np.hypot(e[w,0],e[w,1]),np.hypot(e[w,3],e[w,4]),abs(e[w,5])
    sp=np.hypot(np.gradient(S[:,1],S[:,0]),np.gradient(S[:,2],S[:,0])); g=np.percentile(sp[(S[:,0]>t0)&(S[:,0]<t0+44)],90)
    return [round(float(q),1) for q in o0],round(float(B[:,7].mean()),2),round(float(np.sqrt((hv**2).mean())),2),round(float(hp.max()),1),round(float(z.max()),1),round(float(g),1),[t for _,t in msgs if any(k in t.lower() for k in('vibration','crash','emergency','stopped','glitch'))][:3]
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
    import pickle,queue,multiprocessing as mp
    scs=sys.argv[1].split(','); reps=[int(x) for x in sys.argv[2].split(',')]; n=int(sys.argv[3]); J=[(s,a,r) for r in reps for s in scs for a in ARM]
    t=time.time()
    with ProcessPoolExecutor(n) as e: R=[f.result() for f in [e.submit(fly,s,a,r,60+i) for i,(s,a,r) in enumerate(J)]]
    pickle.dump(R,open('%s/res-%s.pkl'%(D,'_'.join(sys.argv[1:3])[:60]),'wb'))
    print('scenario arm rep | bad IMU onsets, s after the fault | gate open | velNE rms, posNE max, height max | accel p90 | messages')
    for r in sorted(R): print(*r)
    print('%.0f s'%(time.time()-t))
