"""Conditional, matched depth diagnostic on restored decisions. Never run as a player."""
from pathlib import Path
import sys,os,contextlib,subprocess,copy,json,csv
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-paths'
Q=R.parent/'net4-product-review13'
E=R/'probe'
OUT=R/'raw'
LOCK=R/'lock.json'
sys.path.insert(0,str(P))
import runtime as rt,observe,snapshot
from runtime import read,sha,bind,c,A,CPUS
assert P==rt.P
SF='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
def inputs():
    assert sha(P/'lock.json')=='cbfcd9cdc34995085cf344079e2bd251ff925965ce185001a635951dc2003fd9'
    assert observe.freeze()==read(P/'lock.json')
    x=read(P/'results.json')
    au=read(P/'audit.json')
    assert x['permit_targeted_test'] and au['verified']==124 and au['result']==sha(P/'results.json')
    assert au['raw']==sha(P/'matched.json') and au['audit']==sha(P/'audit.py')
    assert all(sha(P/f)==h for f,h in x['digests'].items())
    assert sha(c.screen.SF)==SF and c.DEEP==3000000
    q=au['recount']['persistent']
    assert q['reduced_only']>=17 and q['reduced_many']>=8
    assert q['n']==51 and au['recount']['recovered']['n']==13 and au['recount']['control']['n']==60
    with (P/'last-pass.tsv').open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    rows={observe.label(int(v['game']),int(v['ply'])):v for v in rows}
    assert len(rows)==124
    return rows
def make():
    E.mkdir(exist_ok=True)
    assert not any((E/f).exists() for f in ['syzygy','params.json'])
    out={}
    for f,digest in read(P/'observer.json')['files'].items():
        src=P/'observer'/f
        assert sha(src)==digest
        value=src.read_bytes()
        if f=='zengine.py':
            old='        self.sinfo[12] = int(getattr(self,"tracing",False))'
            value=rt.local.one(value.decode(),old,old+'\n        self.sinfo[16:20] = getattr(self,"override_key",(0,0,0,0))').encode()
        elif f=='zsearch.py':
            old='        # PVS with LMR.'
            value=rt.local.one(value.decode(),old,'''        if (is_root and sinfo[16] == m and sinfo[17] == sinfo[SI_NODES]
                and sinfo[18] == legal and sinfo[19] == depth):
            sinfo[20] += 1
            sinfo[21] = red
            red = 0
'''+old).encode()
        bind(E/f,value)
        out[f]=sha(E/f)
    return out
def spec(data):
    assign={str(cpu):[] for cpu in CPUS}
    costs={key:0 for key in assign}
    def cost(k):
        v=data[k]
        return 300000+int(v['total'])*(2 if v['reduced']=='True' else 1)
    for key in sorted(data,key=cost,reverse=True):
        lane=min(costs,key=costs.get)
        assign[lane].append(key)
        costs[lane]+=cost(key)
    return dict(engine=make(),cpu=assign,teacher=SF,screen=sha(Path(c.screen.__file__)),
        scripts={f:sha(R/f) for f in ('compare.py','PLAN.md')},review={f:sha(Q/f) for f in ('PRIOR.md','REVIEW.md')},
        parent={f:sha(P/f) for f in ('lock.json','matched.json','results.json','audit.json','REPORT.md')})
def save(name,passes):
    import numpy as np
    mat=np.concatenate([m for _,m in passes])
    f=OUT/(name+'.npz')
    assert mat.dtype==np.int32 and mat.shape[1]==36
    if not f.exists():
        temp=f.with_suffix('.part'+str(os.getpid()))
        with temp.open('xb') as fd:np.savez_compressed(fd,rows=mat)
        temp.rename(f)
    with np.load(f,allow_pickle=False) as z:assert np.array_equal(z['rows'],mat)
    return sha(f)
def intervene(trial,d,t,base,idx,e):
    import numpy as np,edges
    trial.tracing=True
    gen=trial.sinfo[5]
    trial.sinfo=np.zeros(32+rt.CAP*36,dtype=np.int64)
    trial.sinfo[5]=gen
    trial.override_key=(e.m,e.n0,e.rank,e.depth)
    trial.replay_limit=(1<<45,d['depth'])
    x=t['decision']
    u,s,dep=trial.search(d['fen'],x['soft'],x['hard'],max_depth=d['depth'])
    info=trial.last_info
    assert not info['fallback'] and not info['forced_move'] and not info.get('partial_iteration_used') and not info['stats']['stop']
    assert s==info['score_cp'] and dep==d['depth']==info['depth']
    assert list(trial.sinfo[20:22])==[1,e.red] and trial.sinfo[5]==x['generation']
    seq=[c.observed(it) for it in info['iterations']]
    assert len(seq)==dep and seq[:-1]==x['sequence'][:-1]
    decision=dict(move=u,score_cp=s,nodes=info['stats']['nodes'],depth=dep)
    assert seq[-1]==decision
    passes=trial.passes
    assert len(passes)>=len(base)
    j=len(base)-1
    for (h,a),(g,b) in zip(base[:j],passes[:j],strict=True):
        assert h==g and np.array_equal(a,b)
    h,a=base[j]
    g,b=passes[j]
    assert all(h[key]==g[key] for key in ('depth','start','alpha','beta'))
    assert np.array_equal(a[:idx],b[:idx])
    post=edges.Edge(*b[idx].tolist())
    for fld in edges.FIELDS[:10]+['cut','newdepth','ext','check','n0','parenttt','parentcheck']:
        assert getattr(e,fld)==getattr(post,fld),(e,post,fld)
    assert post.stage==1 and not post.red and post.requested==post.newdepth and post.cut==1
    assert post.n1>=post.n0 and post.requested-e.requested==e.red>0
    v=dict(decision=dict(observed=decision,sequence=seq,rescue=bool(info.get('rescue_possible',False)),generation=int(trial.sinfo[5])),
           passes=[p for p,m in passes],activation=1,key=list(trial.override_key),index=idx,old=e._asdict(),new=post._asdict())
    board=c.chess.Board(d['fen'])
    for z,off,head,done in edges.headers(v):
        if z>=j:edges.decode(head,passes[z][1],board,done)
    return v,passes
def grade(cpu,b,u,i,k,target,third):
    if u in (target['played'],target['alt']):
        key='played' if u==target['played'] else 'alt'
        return dict(source=key,row=target['values'][key])
    assert b.parse_uci(u)
    if u==third:
        p=c.gradefile(i)
        assert sha(p)==read(A/'replay-files.json')[p.name]
        item=c.unpack(p)['grades'][str(k)]
        assert item['move']==u
        trace=item['trace']
        kind='previous'
    else:
        sys.modules['survey2'].RAW=OUT
        with c.screen.grader(cpu) as teacher:trace=c.query(teacher,b,c.DEEP,u)
        kind='fresh'
    price=trace['trace'][-1]
    w,dr,l=price['wdl']
    assert sum(price['wdl'])==1000 and price['pv'][0]==u
    row=dict(cp=price['cp'],depth=price['depth'],mate=price['mate'],expect2k=2*w+dr,pv=price['pv'])
    return dict(source=kind,row=row,trace=trace)
def run(cpu,seed,name,row,games,alltargets,hashes):
    import numpy as np,edges
    i,k=map(int,name.split('-'))
    g=games[i-1]
    assert g['round']==i
    b,d=next((b,d) for b,d in c.roots(g) if d['ply']==k)
    f=P/'raw'/f'{i:03}.json'
    assert sha(f)==hashes[f.name]
    t=read(f)['traces'][name]
    f=P/'raw'/(name+'.npz')
    assert sha(f)==hashes[f.name]==t['sha']
    target=alltargets[str(i)][str(k)]
    assert d['move']==target['played']==row['played'] and row['alt']==target['alt']
    assert row['reduced'] in ('True','False') and b.occupied.bit_count()==int(row['pieces'])
    eligible=row['reduced']=='True'
    snapshot.restore(seed,P/'states'/(name+'.arrays'),t['state'])
    assert not hasattr(seed,'override_key')
    trial=copy.deepcopy(seed) if eligible else None
    old,base=rt.trace(seed,d)
    assert old==t['decision'] and old['observed']==c.observed(d)
    assert [h for h,a in base]==t['passes']
    with np.load(f,allow_pickle=False) as z:assert np.array_equal(z['rows'],np.concatenate([m for h,m in base]))
    h,a=base[-1]
    calls=[(idx,edges.Edge(*val)) for idx,val in enumerate(a.tolist()) if val[0]==0 and val[10]>=0 and edges.uci(val[1])==target['alt']]
    assert calls and ([e.stage for idx,e in calls]==[0])==eligible
    rec=dict(name=name,group=row['group'],pieces=int(row['pieces']),state=t['state']['sha'],baseline=t['sha'],
        replay=old['observed'],eligible=eligible,matched=True,alt=target['alt'],original=target['values']['played'])
    if not eligible:return rec
    (idx,e),=calls
    assert e.result<=e.alpha and e.cut==1 and e.red==int(row['reduction'])>0
    v,passes=intervene(trial,d,t,base,idx,e)
    v['sha']=save(name,passes)
    rec['test']=v
    if not v['decision']['rescue']:
        rec['grade']=grade(cpu,b,v['decision']['observed']['move'],i,k,target,row['triple'])
    return rec
def ready(name,key):
    p=OUT/(name+'.json')
    if not p.exists():return False
    x=read(p)
    assert x['name']==name and x['lock']==key and x['matched']
    if x['eligible']:assert x['test']['sha']==sha(OUT/(name+'.npz'))
    return True
def lane(cpu):
    assert cpu in CPUS
    with observe.exclusive(R/f'cpu{cpu}.lock'):
        data=inputs()
        job=read(LOCK)
        key=sha(LOCK)
        assert spec(data)==job
        rt.E=E
        seed,env=rt.start(cpu)
        assert json.loads(json.dumps(env))==read(P/'raw'/f'env{cpu}.json')
        games=read(A/'games.json')
        targets=read(A/'replay-lock.json')['targets']
        hashes=read(P/'matched.json')['files']
        for name in job['cpu'][str(cpu)]:
            if ready(name,key):continue
            print(c.now(),'start',name,flush=True)
            r=run(cpu,seed,name,data[name],games,targets,hashes)
            bind(OUT/(name+'.json'),dict(r,lock=key))
            print(c.now(),'matched',name,r['eligible'],flush=True)
def main():
    with observe.exclusive(R/'compare.lock'):
        assert not (R/'verified.json').exists()
        data=inputs()
        job=spec(data)
        bind(LOCK,job)
        key=sha(LOCK)
        OUT.mkdir(exist_ok=True)
        print(c.now(),'start',key,flush=True)
        jobs=[]
        with contextlib.ExitStack() as stack:
            for cpu in CPUS:
                if all(ready(name,key) for name in job['cpu'][str(cpu)]):continue
                log=stack.enter_context((R/f'cpu{cpu}.log').open('a',encoding='utf8'))
                jobs.append(subprocess.Popen([sys.executable,'-B','-u',str(R/'compare.py'),str(cpu)],
                    stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS))
            codes=[p.wait() for p in jobs]
            print(c.now(),'exits',codes,flush=True)
            if any(codes):raise RuntimeError('review logs')
        assert spec(inputs())==job and sha(LOCK)==key
        assert all(ready(k,key) for k in data)
        bind(R/'verified.json',dict(lock=key,count=len(data),files={f.name:sha(f) for f in sorted(OUT.glob('*'))}))
        print(c.now(),'verified',len(data),sha(R/'verified.json'))
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)==1:main()
    else:lane(int(sys.argv[1]))
