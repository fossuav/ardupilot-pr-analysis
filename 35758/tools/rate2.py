import pickle,collections,statistics as st,os
L,r=pickle.load(open('an.pkl','rb')); Pm={q[0]:q[4] for q in r}; err={q[0]:q[2] for q in r}; msg={q[0]:q[3] for q in r}
V3={0x33,0x34,0x35,0x36,0x37,0x3A,0x3B,0x3D}
rate={}
for f in os.listdir('ekf2'):
    k=int(f[:4])-1; a=collections.defaultdict(list)
    for l in open('ekf2/'+f):
        if l[0]=='H':
            _,i,h=l.split(); a[int(i)].append(float(h))
    ids=[int(Pm[k].get(n,0))>>16&255 for n in('INS_ACC_ID','INS_ACC2_ID','INS_ACC3_ID')]
    for i,v in a.items():
        h=st.median(v); t=ids[i] if i<3 else 0
        rate[(k,i)]=h if t in V3 or t in(0x2B,0x39) or h<3000 else h/ (4 if h<6000 else 4)
pickle.dump(rate,open('rate2.pkl','wb'))
