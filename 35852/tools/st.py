import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lu import *
m=conn(60); f=ftp(m); f.cmd_rm(["/APM/scripts/abunbuf.lua"]); f.process_ftp_reply("RemoveFile",timeout=10); pset(m,"SERIAL7_PROTOCOL",-1); pset(m,"FSTRATE_ENABLE",3)
for div in (1,2):
    pset(m,"FSTRATE_DIV",div); time.sleep(6); W={0:[],1:[]}; t=time.time(); dr=0
    while time.time()-t<(76 if div==1 else 40):
        m.mav.heartbeat_send(6,8,0,0,0); q=m.recv_match(type="STATUSTEXT",blocking=True,timeout=1)
        g=q and re.match(r"J([01]) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$",q.text)
        if g: v=list(map(int,g.groups())); W[v[0]].append(v[1:])
    for k in(0,1):
        r=W[k]; z=lambda i:sum(x[i] for x in r); print("DIV",div,"old" if k==0 else "new","windows",len(r),"samples",z(0),"| from before lock: mean %.0f cycles, worst"%(z(2)/z(1)),sorted(x[3] for x in r)[-6:],"| woke to empty buffer",z(4),"| popped without waiting",z(5),"| old-stamp >50000:",z(6))
m.close()
