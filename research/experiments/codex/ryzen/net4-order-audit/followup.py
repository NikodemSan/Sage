from analyze import *
def run():
    p=[];ids=[];links=[]
    for i,c in enumerate(cases):
        with np.load(R/f'raw/{i:03}.npz') as a:
            L=a['loops'];s=a['probes']
            s=s[s[:,9]>=2]
            L=L[(L[:,8]&3==0)&(L[:,4]>=1)&(L[:,4]<=5)&(L[:,1]>=0)]
            L=L[L[:,0].argsort()]
            links.extend(L[np.searchsorted(L[:,0],s[:,0])])
            p.extend(s);ids.extend([i]*len(s))
    p=np.array(p);L=np.array(links)
    test=np.array([cases[i]['test'] for i in ids])
    fam=np.array([cases[i]['eco'][:2] for i in ids])
    m=p[:,10:98].reshape(-1,4,22)
    rank=np.tile(np.arange(4),(len(m),1))
    valid=rank<p[:,9,None]
    y=(m[:,:,20]>=0)&valid
    cost=m[:,:,21]
    safe=m[:,:,13].astype(bool)
    check=m[:,:,12].astype(bool)
    # Reuse frozen coefficients for rankings. Constants within a node drop out.
    def pred(menu):
        w=read('models.json')[menu]
        z=rank*w['rank']
        for k,name in enumerate(['main','last','two','three','four','killer1','killer2','counter',None,'srcThreat','dstThreat','check','see','forward',None,'edge','samePiece','defendedBefore'],1):
            if name in w:z+=m[:,:,k]*w[name]
        for pt in range(1,6):z+=(m[:,:,9]==pt)*w.get('piece'+str(pt),0.)
        return z
    t=pred('tactics');s=pred('cheap')
    methods={'picker':-rank,'safe':safe.astype(float),'check':check.astype(float),'cheap':s,'cheapSee':s+safe*2.7974054264,
         'cheapCheck':s+check*1.2659006933,'tactics':t,'noSee':t-safe*2.7974054264,'noCheck':t-check*1.2659006933,'ideal':np.where(y,1/(1+cost),0.)}
    first=p[:,3]==0
    assert np.all((L[first,5]==3)&(L[first,6]==1)==y[first,0])
    def one(sub):
        actual=L[sub]
        out=dict(n=sub.sum(),unsafeFirst=(~safe[sub,0]).sum(),baselineQuietSearched=(actual[:,7]>0).sum(),
          firstCut=y[sub,0].sum(),cutUnsafe=(y[sub,0]&(~safe[sub,0])).sum(),any=y[sub].any(1).sum(),
          workToCutoffIfFirstUnsafe=np.where((actual[:,5]==3)&(~safe[sub,0]),actual[:,2]-actual[:,1],0).sum())
        for name,z in methods.items():
            order=np.argsort(np.where(valid,-z.astype(float),np.inf),axis=1,kind='stable')
            hit=np.take_along_axis(y,order,axis=1)
            work=((np.cumsum(hit,axis=1)-hit==0)*np.take_along_axis(cost,order,axis=1)).sum(1)
            if name=='picker':base=work
            win=(hit[:,0]&~y[:,0])[sub]
            loss=(~hit[:,0]&y[:,0])[sub]
            out[name]=dict(hit=hit[sub,0].mean(),changed=(order[sub,0]!=0).sum(),improved=win.sum(),lost=loss.sum(),gain=(win.sum()-loss.sum())/sub.sum(),
             nodes=work[sub].sum(),saved=(base[sub]-work[sub]).sum(),saving=1-work[sub].sum()/base[sub].sum())
        return out
    out={}
    for q,mask in [('test',test),('train',~test)]:
        out[q]={k:one(mask&sub) for k,sub in [('all',first|~first),('first',first),('later',~first),
          ('first12',first&(p[:,1]<=2)),('first35',first&(p[:,1]>2)),('firstUnsafe',first&~safe[:,0]),('firstSafe',first&safe[:,0])]}
    for code in set(fam[test]):
        out.setdefault('byFamily',{})[str(code)]=one(test&(fam==code)&first)
    save('followup.json',out)
    for k,r in out['test'].items():
        print(k,{n:a for n,a in r.items() if type(a)!=dict})
        for n in ['safe','cheapSee','cheapCheck','tactics','noSee','noCheck','ideal']:
            a=r[n];print(n,round(a['gain']*100,2),a['improved'],a['lost'],a['saved'],round(a['saving']*100,2))
    print('families',[(n,sum(r[n]['gain']>0 for r in out['byFamily'].values()),sum(r[n]['saved']>0 for r in out['byFamily'].values()))for n in methods])
if __name__=='__main__':run()
