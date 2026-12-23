import os,hashlib,pickle
def h(p):
    z=os.path.getsize(p)
    with open(p,'rb') as f:
        m=hashlib.md5(f.read(1<<20)); f.seek(max(0,z-(1<<20))); m.update(f.read())
    return z,m.hexdigest()
A=[l.rstrip('\n').split('\t') for f in('l.rp','l.sfd') for l in open(f)]; seen={}; dup=set()
for t,p in A:
    k=h(p)
    if k in seen: dup.add(p)
    else: seen[k]=p
print('unique logs',len(seen),'duplicates dropped',len(dup))
R=pickle.load(open('score.pkl','rb')); pickle.dump([r for r in R if r['path'] not in dup],open('score_dd.pkl','wb'))
H=[l for l in open('l.hit') if l.split('\t')[1].strip() not in dup]; print('hit logs unique',len(H),'rp',sum(l.startswith('rp') for l in H))
