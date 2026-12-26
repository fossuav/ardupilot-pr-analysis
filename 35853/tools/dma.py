import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lu import *
def get(m):
    o=os.path.join(HERE,"dma.txt")
    if os.path.exists(o): os.remove(o)
    f=ftp(m); f.cmd_get(["@SYS/dma.txt",o]); f.process_ftp_reply("OpenFileRO",timeout=20); return open(o).read()
m=conn(60); ver(m); get(m); time.sleep(3); a=get(m)
for i in (246,): m.mav.command_long_send(*T(m),i,0,0,0,0,0,0,0,0)
E={}; e=time.time()+40; o=set()
for mid in (11030,291,290): m.mav.command_long_send(*T(m),511,0,mid,100000,0,0,0,0,0)
while time.time()<e:
    m.mav.heartbeat_send(6,8,0,0,0); q=m.recv_match(blocking=True,timeout=1)
    if not q: continue
    if q.get_type().startswith("ESC_"): E.setdefault(q.get_type(),[0,None]); E[q.get_type()][0]+=1; E[q.get_type()][1]=str(q)[:230]
    if q.get_type()=="STATUSTEXT" and re.search("nternal|NULL|atchdog|RCOut|ESC|rror",q.text): o.add(q.text)
b=get(m); g=lambda s:list(map(int,re.search(r"AB (\d+) (\d+) (\d+) (\d+)",s).groups())); x,y=g(a),g(b); s=(y[0]-x[0])/1000
print("over %.0fs: dshot_send %.0f/s, given up %d, dshot_send_command %d (total since boot %d)"%(s,(y[1]-x[1])/s,y[2]-x[2],y[3]-x[3],y[3])); print(b.strip()); print("ESC:",E or "no ESC telemetry"); print("text:",o); m.close()
