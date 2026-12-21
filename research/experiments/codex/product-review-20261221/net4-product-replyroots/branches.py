"""Re-root two arms independently. No engine modifications."""
from pathlib import Path
import os,copy,sys,json,subprocess,contextlib
R=Path(__file__).resolve().parent
D=R.parent
P=D/'net4-product-paths'
Q=D/'net4-product-recognition'
OUT=R/'raw'
sys.path.insert(0,str(P))
import runtime as rt,snapshot,observe
from runtime import read,bind,sha,c,A,CPUS
LOCK=R/'lock.json'
def inputs():
    assert sha(P/'lock.json')=='cbfcd9cdc34995085cf344079e2bd251ff925965ce185001a635951dc2003fd9'
    assert observe.freeze()==read(P/'lock.json')
    assert sha(P/'matched.json')=='98d51273986f6c51adf8526e55d4e50aa2bb2f024f0523dcc00c3068213eb7a8'
    assert sha(Q/'recognition.json')=='753a067105914477545565df0570c6893da63779815003a2c76943e1f8f2e1cf'
    rows={observe.label(w['game'],w['ply']):w for w in read(Q/'recognition.json') if w['group']!='other'}
    assert len(rows)==124
    return rows
def freeze(rows):
    jobs={str(i):[] for i in CPUS}
    costs={k:0 for k in jobs}
    for w in sorted(rows,key=lambda u:rows[u]['nodes'],reverse=True):
        k=min(costs,key=costs.get)
        jobs[k].append(w)
        costs[k]+=500000+3*rows[w]['nodes']
    return dict(jobs=jobs,paths=sha(P/'lock.json'),frozen=sha(P/'matched.json'),parent=sha(Q/'recognition.json'),
        scripts={f:sha(R/f) for f in ['PLAN.md','branches.py']},plan=sha(P/'observer.json'),
        teacher=sha(A/'decisions.json'),cpus=list(CPUS))
def complete(name,lock):
    f=OUT/(name+'.json')
    if not f.exists():return False
    x=read(f)
    assert x['lock']==lock and x['name']==name and x['matched']
    return True
def probe(e,d,move,n):
    b=c.chess.Board(d['fen'])
    b.push_uci(move)
    legal=[u.uci() for u in b.legal_moves]
    cap=(n//256)*256
    v=dict(move=move,fen=b.fen(),cap=cap,count=len(legal),seq=[],nodes=0,rescue=False)
    if cap==0 or len(legal)<2:return v
    gen=int(e.sinfo[5])
    h=e.game_hashes.copy()
    assert not e.tracing
    e.replay_limit=(cap,0)
    u,s,dep=e.search(b.fen(),1000,2000,allow_rescue=False)
    info=e.last_info
    assert int(e.sinfo[5])==(gen+1)%256
    assert e.game_hashes[:-1]==h and len(e.game_hashes)<=600
    assert u in legal and not info['forced_move']
    seq=[c.observed(z) for z in info['iterations']]
    count=info['stats']['nodes']
    assert count<=cap and all(z['move'] in legal and z['depth']==j+1 and 0<z['nodes']<=count for j,z in enumerate(seq))
    assert all(x['nodes']<y['nodes'] for x,y in zip(seq,seq[1:]))
    assert dep==len(seq)
    v.update(seq=seq,nodes=count,stop=int(info['stats']['stop']),generation=int(e.sinfo[5]),
        rescue=bool(info.get('rescue_possible')),partial=bool(info.get('partial_iteration_used')),
        returned=[u,s,dep],hash=int(e.game_hashes[-1]),fallback=info['fallback'])
    return v
def process(seed,key,q,games,files,targets):
    i,k=q['game'],q['ply']
    g=games[i-1]
    d,=[z for z in g['timeline'] if z['ply']==k]
    assert g['round']==i and d['fen']==q['fen'] and d['nodes']==q['nodes']
    f=P/'raw'/f'{i:03}.json'
    assert sha(f)==files[f.name]
    t=read(f)['traces'][key]
    snapshot.restore(seed,P/'states'/(key+'.arrays'),t['state'])
    old=c.line(seed,d)
    assert old==t['decision'] and old['observed']==c.observed(d)
    assert not old['stop'] and not old['rescue'] and not old['partial']
    a=targets[str(i)][str(k)]
    assert a['played']==d['move'] and a['alt']==q['alt'] and a['alt']!=a['played']
    # Only one extra live engine per process. Deep copy includes TT and histories.
    initial=len(seed.game_hashes)
    vals={}
    for option in ['played','alt']:
        e=copy.deepcopy(seed)
        assert e.tt.ctypes.data!=seed.tt.ctypes.data and e.game_hashes==seed.game_hashes
        vals[option]=probe(e,d,a[option],d['nodes'])
        del e
    assert len(seed.game_hashes)==initial
    return dict(matched=True,name=key,group=q['group'],state=t['state']['sha'],control=old,arms=vals,hist=initial)
def lane(cpu):
    assert cpu in CPUS
    with observe.exclusive(R/f'cpu{cpu}.lock'):
        rows=inputs()
        job=read(LOCK)
        lock=sha(LOCK)
        assert job==freeze(rows)
        seed,env=rt.start(cpu)
        assert json.loads(json.dumps(env))==read(P/'raw'/f'env{cpu}.json')
        games=read(A/'games.json')
        files=read(P/'matched.json')['files']
        targets=read(A/'replay-lock.json')['targets']
        for key in job['jobs'][str(cpu)]:
            if complete(key,lock):continue
            print(c.now(),'begin',key,flush=True)
            out=process(seed,key,rows[key],games,files,targets)
            bind(OUT/(key+'.json'),dict(out,lock=lock,cpu=cpu))
        print(c.now(),'finished',cpu,flush=True)
def main():
    with observe.exclusive(R/'run.lock'):
        assert not (R/'verified.json').exists()
        rows=inputs()
        job=freeze(rows)
        bind(LOCK,job)
        lock=sha(LOCK)
        OUT.mkdir(exist_ok=True)
        print(c.now(),'launch',lock,len(rows),flush=True)
        procs=[]
        with contextlib.ExitStack() as stack:
            for cpu in CPUS:
                if all(complete(k,lock) for k in job['jobs'][str(cpu)]):continue
                f=stack.enter_context((R/f'cpu{cpu}.log').open('a'))
                procs.append(subprocess.Popen([sys.executable,'-B','-u',str(R/'branches.py'),str(cpu)],stdout=f,stderr=f,
                    creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS))
            codes=[p.wait() for p in procs]
            print(c.now(),'exits',codes,flush=True)
            if any(codes):raise RuntimeError('see cpu logs')
        assert freeze(inputs())==job and sha(LOCK)==lock and all(complete(k,lock) for k in rows)
        bind(R/'verified.json',dict(lock=lock,count=len(rows),files={p.name:sha(p) for p in sorted(OUT.glob('*.json'))}))
        print(c.now(),'verified',len(rows),flush=True)
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)>1:lane(int(sys.argv[1]))
    else:main()
