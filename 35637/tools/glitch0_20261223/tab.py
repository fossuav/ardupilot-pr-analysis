import pickle,numpy as np,collections,re
R=pickle.load(open('score_dd.pkl','rb'));A=['full8','sq','sq8','sq8bi','sqv8','sqp8','q8','lag8','r25','r25_8']
C=[]
for r in R:
    for c in r['cores']:
        if 'full' not in c['arm'] or len(c['arm'])<11: continue
        p=r['path'];s=p.split('/fleet/')[-1].split('/g0/')[-1]
        c['path']=s; c['rp']=r['tree']=='rp'
        g=s.split('/'); c['grp']='RP2350' if c['rp'] else ('/'.join(g[:2]) if g[0] in('logs','support') else g[0]+'/'+g[1][:0])
        f=c['arm']['full']; c['div']=not(f['vset']<5) if f['vset']==f['vset'] else not (f['vall']<15)
        C.append(c)
print('cores',len(C),'arms short',sum(len(r['cores']) for r in R)-len(C),'diverged on full weight',sum(c['div'] for c in C),'logs',len({c['path'] for c in C}))
def tab(name,D):
    print('\n== %s: %d cores, %d logs, %d groups'%(name,len(D),len({c['path'] for c in D}),len({c['grp'] for c in D})))
    for m,th in(('vset',.05),('vimu',.05),('vimu2',.05),('pset',.3),('pmax',1)):
        print('  %-5s full median %.2f'%(m,np.nanmedian([c['arm']['full'][m] for c in D]) if D else np.nan),end='')
        for a in A:
            x=np.array([(c['arm']['full'][m],c['arm'][a][m]) for c in D]);x=x[np.isfinite(x).all(1)]
            if not len(x): continue
            d=x[:,1]-x[:,0];q=np.maximum(th,.05*x[:,0]);print(' | %s %d+ %d- %+.2f/%+.1f'%(a,(d<-q).sum(),(d>q).sum(),d.mean(),d[abs(d).argmax()]),end='')
        print()
    for m in('sv','sp'): print('  %s rows'%m,' '.join('%s %d'%(a,sum(c['arm'][a][m] for c in D)) for a in['full']+A))
    print('  would trip failsafe',' '.join('%s %d'%(a,sum(c['arm'][a]['fs']>=10 for c in D)) for a in['full']+A))
ok=[c for c in C if not c['div']]
bad=lambda c:c['bad']>0 or c['clip']>0 or (c['dis']==c['dis'] and c['dis']>1)
tab('all not diverged',ok); tab('IMU suspect',[c for c in ok if bad(c)]); tab('IMU not suspect',[c for c in ok if not bad(c)])
tab('RP2350',[c for c in C if c['rp']]); tab('throw quad and other logs/',[c for c in ok if not c['rp'] and not c['grp'].startswith('support')]); tab('diverged on full weight',[c for c in C if c['div']])
pickle.dump(C,open('cores_dd.pkl','wb'))
