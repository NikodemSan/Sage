from abuild import *
jobs=[['g0'],['g1'],['g5'],['g7'],['g8']]
def worker(i,keys):
    k=keys[0]
    z=load_engine(read(P/'cases.json')[k]['case'].get('arm','pin'),i)
    import zboard as zb
    with np.load(W/f'state/{k}.npz',allow_pickle=False) as f:a=[f[str(j)] for j in range(len(f.files))]
    a=[v.item() if not v.shape else v for v in a]
    prior=read(P/f'raw/child-{k}.json')
    w=read(W/f'raw/windows-{k}.json')
    q=w['results']['ordinary']
    j=prior['hits'][0];row=prior['check']['rows'][j]
    ng=read(W/'raw/causal-g5.json')
    neg=ng['arms']['normal']['baseline']['parent']['key']
    mc=next(x['key'] for x in ng['second']['a'] if x['index']==157)
    limit=max(20000,2*(row['before']-int(a[9][0]))+2000)
    def trial(action=None,skip=0,limit=limit):
        v=[x.copy() if isinstance(x,np.ndarray) and (j0<=19 or j0==23) else x for j0,x in enumerate(a)]
        s=np.zeros(25000+len(columns)*limit,dtype=np.int64);s[:65]=a[9][:65];s[12]=0;s[69]=1;s[78]=limit;s[80]=-1
        if k=='g5':s[95]=neg;s[96]=mc;s[92]=skip
        if action:
            idx,act,lo,hi=action
            s[81:85]=[idx+1,lo,hi,act]
        v[9]=s;v[10][0]=time.perf_counter()+120
        score=int(z.negamax(*v))
        assert not s[1] and s[90]==int(action is not None)
        t=s[25000:].reshape(-1,len(columns))[:s[79]]
        rows=parse(s)
        assert rows[:j]==prior['check']['rows'][:j] and rows[j]['before']==row['before'] and rows[j]['move']==row['move']
        return dict(score=score,move=zb.move_to_uci(int(s[3])) if s[3] else None,nodes=int(s[0]),accepted=v[7]<score<v[8],first=int(s[71]),reply=[r for r in rows if r['move']==row['move']],skipDepth=int(s[94]),skipMulti=int(s[97]),rows=rows),t
    b,t=trial()
    assert all(b[f]==prior['check'][f] for f in ['move','score','nodes','rows'])
    loc=np.where((t[:,12]==row['before'])&(t[:,1]==2)&(t[:,2]==q['top']['key'])&(t[:,4]==row['actual']))[0]
    assert len(loc)==1
    pos=int(loc[0])
    assert t[pos,14]==-q['score'] and t[pos,13]==row['after']
    tests={'base':(None,0),'replyWide':((pos,1,-32000,32000),0)}
    if q['top']['reason']=='tt':tests['replySkip']=((pos,2,0,0),0)
    if k=='g5':
        f=pos+108
        assert t[f,2]==neg and t[f,15]==1 and t[f,4]==18
        tests.update(skip=((f,2,0,0),0),skipDepth=((f,2,0,0),1),skipBoth=((f,2,0,0),3),finite=((f,1,-100,-26),0),lower=((f,1,-27,32000),0),wide=((f,1,-32000,32000),0))
    out={}
    for key,(act,mask) in tests.items():
        r,u=trial(act,mask,limit=pos+2500) if act else (b,t)
        if act:
            idx=act[0]
            assert np.array_equal(t[:idx,:13],u[:idx,:13]) and np.array_equal(t[idx,[0,1,2,3,4,7,8,9,10,11,12]],u[idx,[0,1,2,3,4,7,8,9,10,11,12]])
        r['entry']=info(u,pos)
        if k=='g5' and key!='replyWide':
            r['line']=[dict(index=n,**info(u,n)) for n in range(pos,min(len(u),int(u[pos,22]))) if n==pos or (n==pos+107 or n==f or u[n,0]==f or (u[n,0]>=0 and u[u[n,0],0]==f and u[n,8]!=0 and u[n,10]==1))]
        out[key]=r
        print(k,key,[x['score'] for x in r['reply']],r['first'],r['move'],r['score'],r['accepted'],r['nodes'],r['skipDepth'],r['skipMulti'],flush=True)
        del u
    write(W/f'raw/scout-{k}.json',dict(plan=sha(W/'scout.json'),index=pos,tests=tests,results=out))
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2:])
    else:
        write(W/'scout.json',dict(script=sha(Path(__file__)),jobs=jobs,design='From natural last root call replay with scout and subsequent normal PVS enabled. Skip immediate TT cutoff only where present. Widen only nominated scout window keeping its depth and cut flag as diagnostic. At g5 fxe3 also bypass TT with either neutral Qf3 depth or both interventions, finite, lower and wide windows. Trace root result and fail status.'))
        batch(jobs,__file__)

