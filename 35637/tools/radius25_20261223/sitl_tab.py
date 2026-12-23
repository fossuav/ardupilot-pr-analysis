import pickle,glob,collections,numpy as np,sys
R=pickle.load(open(sorted(glob.glob('res-*'),key=__import__('os').path.getmtime)[-1],'rb')); G=collections.defaultdict(list)
for r in R:
    if len(r)>5: G[r[0],r[1]].append(r)
print('%-10s %-5s n | first detection each run | velNE rms | posNE max | height max (medians)'%('',''))
for s in dict.fromkeys(r[0] for r in R):
    for a in('off','head','new'):
        g=G[s,a]; m=lambda i:np.median([x[i] for x in g]) if g else float('nan')
        print('%-10s %-5s %d | %-28s | %5.2f | %6.1f | %5.1f'%(s,a,len(g),[x[3][0] if x[3] else '-' for x in g],m(5),m(6),m(7)))
