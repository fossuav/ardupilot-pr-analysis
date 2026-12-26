import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lu import *
from statistics import mean,pstdev
if "setup" in sys.argv:
    m=conn(); f=ftp(m); f.cmd_rm(["/APM/scripts/abunbuf.lua"]); f.process_ftp_reply("RemoveFile",timeout=10)
    pset(m,"SERIAL7_PROTOCOL",-1); pset(m,"FSTRATE_ENABLE",3); time.sleep(1); reboot(m)
for div in (1,2) if "div" in sys.argv else (2,):
    m=conn(60)
    pset(m,"FSTRATE_DIV",div); time.sleep(4); W={0:[],1:[]}; D={}; o=set(); t=time.time()
    while time.time()-t<50:
        m.mav.heartbeat_send(6,8,0,0,0); q=m.recv_match(type="STATUSTEXT",blocking=True,timeout=1)
        if not q: continue
        g=re.match(r"I([01]) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$",q.text)
        if g: v=list(map(int,g.groups())); W[v[0]].append(v[1:]); continue
        g=re.match(r"D (\d+) (\d+) (\d+) cyc (\d+) (\d+) pass/s (\d+)",q.text)
        if g: v=list(map(int,g.groups())); D.setdefault(v[0],[]).append(v[1:]); continue
        if "PreArm" not in q.text: o.add(q.text)
    print("== FSTRATE_DIV",div)
    for k in (0,1):
        r=W[k][1:]
        if len(r)<2: print("no windows",k,len(r)); continue
        lat=[x[2]/x[1]/400. if x[1] else 0 for x in r]; ctx=[x[4]*1e6/x[5] for x in r]; rate=[x[0]*1e6/x[5] for x in r]
        print("%s windows %d pushes/s %.0f, wakes %.0f%%, signal->sample cycles mean %.0f (sd %.0f) worst %d, ctx switches/s %.0f (sd %.0f), per push %.2f"%("old" if k==0 else "new",len(r),mean(rate),100*sum(x[1] for x in r)/sum(x[0] for x in r),mean([l*400 for l in lat]),pstdev([l*400 for l in lat]),max(x[3] for x in r),mean(ctx),pstdev(ctx),mean(c/a for c,a in zip(ctx,rate))))
    for k in sorted(D): r=D[k]; print("delay(%d): old %.1f us new %.1f us | condition cycles %d -> %d | delay passes/s %s"%(k,mean(x[0] for x in r),mean(x[1] for x in r),min(x[2] for x in r),min(x[3] for x in r),[x[4] for x in r]))
    print("other:",[x for x in o if re.search("nternal|ropped|rror|NULL|atchdog",x)]); m.close(); sys.stdout.flush()
