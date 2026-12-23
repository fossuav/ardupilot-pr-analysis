from sweep import *
L=os.environ['G0_DIR']+'/log3.bin'
S=[.9,.95,.97,.99,1,1.01,1.03,1.05,1.1,1.2,1.4,1.6,2]; J=[(o,s) for o in(0,1) for s in S]
with P(12) as e: R=list(e.map(lambda j:go('rp',L,j[0],25,j[1]),J))
for (o,s),r in zip(J,R):
    V,B=r['XV'],r['XB']; w=(V[:,0]>268e6)&(V[:,0]<285e6); ev=np.hypot(V[:,2]-V[:,5],V[:,3]-V[:,6])[w]
    b=B[(B[:,7]==1)&(B[:,0]>262e6)&(B[:,0]<300e6)]; G=r['XGPS']; 
    lo=V[w][:,10]>=1; bb=V[w][:,18]==1
    print('option %d threshold x%.2f: bad IMU from %s, refused %2d of %d, velocity error vs GPS rms %.1f, last over 15 m/s at %.1f'%(o,s,'%.1f'%(b[0,0]/1e6) if len(b) else 'never',(lo&~bb).sum(),w.sum(),np.sqrt((ev**2).mean()),V[w][ev>15,0].max()/1e6))
