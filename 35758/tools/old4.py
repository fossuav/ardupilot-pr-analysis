# older Invensense sensors count a clip once per FIFO read as well as once per averaged sample: at worst one clipped 4kHz sample reads as a whole 1kHz one
import pickle,statistics as st
from an import load
L,r=pickle.load(open('an.pkl','rb')); Pm={x[0]:x[4] for x in r}; q=pickle.load(open('arm.pkl','rb')); rate=pickle.load(open('rate3.pkl','rb'))
for div in(1,2):
    n=[set() for _ in range(10)]
    for k,res,sp,*_ in q:
        ids=[int(Pm[k].get(x,0))>>16&255 for x in('INS_ACC_ID','INS_ACC2_ID','INS_ACC3_ID')]
        V=None
        for a,b,i in {(y[1],y[2],y[3]) for y in res if y[5]}:
            if i>2 or ids[i] not in(0x13,0x2c,0x2d,0x2e,0x2f,0x30,0x27,0x28,0x22,0x16): continue
            V=V or load(k)[0]; w=[x for x in V[i] if a-2<=x[0]<=b+.2]; R=rate[(k,i)]
            for ph in range(10):
                t=int(a)-1+ph/10.; j=0; last=None; s=0
                while t<=b:
                    while j+1<len(w) and w[j+1][0]<=t: j+=1
                    if w[j][0]<=t:
                        d=(w[j][1]-last) if last is not None else 0; last=w[j][1]
                        s=s+1 if t>=a and d>.01*div*R else 0
                        if s==4: n[ph].add((k,a))
                    t+=1
    c=sorted(len(x) for x in n); print('count divided by',div,': armed periods warned by an older Invensense',c[0],'-',c[-1],'median',st.median(c))
