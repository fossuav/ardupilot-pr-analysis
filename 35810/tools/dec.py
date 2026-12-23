import sys,struct
from collections import Counter
f,rate,pins,mode=sys.argv[1],float(sys.argv[2]),[int(x) for x in sys.argv[3].split(',')],sys.argv[4]
d=struct.unpack('<32760H',open(f,'rb').read())
for p in pins:
    b=[(v>>p)&1 for v in d]; e=[i for i in range(1,len(b)) if b[i]!=b[i-1]]
    if mode=='pwm':
        r=[i for i in e if b[i]]; w=[(next((x for x in e if x>i),None),i) for i in r]; w=[(x-i)/rate for x,i in w if x]
        per=[(y-x)/rate for x,y in zip(r,r[1:])]
        print('pin %d: %d pulses, width us %s, period us %s'%(p,len(w),sorted(set(round(x) for x in w)),sorted(set(round(x) for x in per)))); continue
    # dshot: idle level is the level of the longest run; pulses are the other level
    runs=[(y-x,b[x]) for x,y in zip([0]+e,e+[len(b)])]; idle=max(runs)[1]
    st=[i for i in e if b[i]!=idle]; frames=[];cur=[]
    for i in st:
        j=next((x for x in e if x>i),None)
        if j is None: break
        if cur and (i-cur[-1][0])/rate>12: frames.append(cur);cur=[]
        cur.append((i,j-i))
    if cur: frames.append(cur)
    vals=Counter(); bad=0; bt=[]; wid=[[],[]]
    for fr in frames:
        if len(fr)!=16: bad+=1; continue
        T=(fr[15][0]-fr[0][0])/15; bt.append(T/rate); v=0
        for i,w in fr: bit=int(w/T>.5625); v=v*2+bit; wid[bit].append(w/T)
        n=v>>4; c=(n^(n>>4)^(n>>8))&15
        ok='ok' if c==(v&15) else ('ok-inverted' if (c^15)==(v&15) else 'BADCRC'); vals[(v>>5,ok)]+=1
    gaps=[(y[0][0]-x[0][0])/rate for x,y in zip(frames,frames[1:])]
    a=lambda l: sum(l)/len(l) if l else 0
    print('pin %d: idle %d, %d frames (%d cut/odd), bit %.3f us (%.0f kbit/s), 0=%.1f%% 1=%.1f%%, period %.0f-%.0f us, values %s'%(p,idle,len(frames),bad,a(bt),1000/a(bt) if bt else 0,100*a(wid[0]),100*a(wid[1]),min(gaps or [0]),max(gaps or [0]),dict(vals)))
