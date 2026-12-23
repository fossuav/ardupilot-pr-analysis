# esc.py erpm_period pupdr_word out.bin pins... : one looped GCR reply as GPIO pull settings, 1 word per bit
import sys,struct
v=int(sys.argv[1]); w=int(sys.argv[2],16); pins=[int(x) for x in sys.argv[4:]]
c=v; c=(c^(c>>4)^(c>>8))&15; pkt=v<<4|(c^15)
dec=[0,0,0,0,0,0,0,0,0,9,10,11,0,13,14,15,0,0,2,3,0,5,6,7,0,0,8,1,0,4,12,0]; enc={}
for i,d in enumerate(dec):
    if d or i==25: enc[d]=i
enc[0]=0x19 if 0 not in enc else enc[0]
g=0
for n in (12,8,4,0): g=g<<5|enc[(pkt>>n)&15]
lev=0; l=[0]
for i in range(19,-1,-1):
    if g>>i&1: lev^=1
    l.append(lev)
def word(x):
    r=w
    for p in pins: r=r&~(3<<2*p)|((1 if x else 2)<<2*p)
    return r
d=[word(1)]*13+[word(x) for x in l]+[word(1)]*12
open(sys.argv[3],'wb').write(struct.pack('<%dI'%len(d),*d)); print(len(d),'words, gcr %05x levels %s'%(g,''.join(map(str,l))))
