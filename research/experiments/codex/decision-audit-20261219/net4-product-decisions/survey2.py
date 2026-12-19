"""Two-pass, fixed-node, per-game resumable diagnosis of played Product decisions."""
import contextlib, datetime, gzip, hashlib, json, os, subprocess, sys, time
from pathlib import Path
from inventory import R,A,SF,CPUS,roots,read,sha,store,validate
sys.path.insert(0,str(A))
import screen
import chess.engine
assert screen.SF==SF and screen.CPUS==CPUS
RAW=R/'raw'
NOM=160000
PRICE=320000
DEEP=3000000

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def ck():
    return dict(correction=sha(R/'correction.json'),updated=sha(R/'survey2.py'),plan=sha(R/'PLAN.md'),inventory=sha(R/'inventory.json'),games=sha(R/'games.json'),
                script=sha(R/'survey.py'),inputs=sha(R/'inventory.py'),judge=sha(SF),screen=sha(A/'screen.py'),
                build=sha(A/'build.py'),budgets=[NOM,PRICE,DEEP],lanes=list(CPUS))
def unpack(p):
    with gzip.open(p,"rb") as f:return json.load(f)
def pack(p,obj):
    tmp=p.with_suffix(f'.{os.getpid()}.tmp')
    payload=json.dumps(obj,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
    with tmp.open('xb') as f:f.write(gzip.compress(payload,compresslevel=2,mtime=0))
    assert unpack(tmp)==obj
    tmp.rename(p)
def query(eng,b,budget,u=None):
    trace=[]; maximum=0
    with eng.analysis(b,chess.engine.Limit(nodes=budget),game=object(),
                      root_moves=None if u is None else [b.parse_uci(u)]) as it:
        for x in it:
            maximum=max(maximum,int(x.get('nodes',0)))
            if not x.get('pv') or 'score' not in x or 'wdl' not in x or x.get('upperbound') or x.get('lowerbound'):
                continue
            pv=[m.uci() for m in x['pv'][:10]]
            score=x['score'].pov(b.turn)
            assert u is None or pv[0]==u
            trace.append(dict(cp=score.score(mate_score=10000),mate=score.mate(),
                        wdl=list(x['wdl'].pov(b.turn)),pv=pv,depth=x['depth'],nodes=x['nodes']))
    result=dict(max_nodes=maximum,trace=trace)
    if not trace or (maximum<budget and trace[-1]['mate'] is None and trace[-1]['depth']!=245):
        pack(RAW/f'early-{os.getpid()}-{time.time_ns()}.gz',dict(fen=b.fen(),u=u,budget=budget,trace=result))
        raise AssertionError((b.fen(),u,budget,maximum))
    return result
def diff(vals,a,p):
    def measure(u):
        row=vals[u]['trace'][-1]
        w,d,l=row['wdl']
        return 2*w+d,max(-300,min(300,row['cp']))
    wa,ca=measure(a);wp,cp=measure(p)
    return dict(delta2k=wa-wp,cp=ca-cp)
def flagged(x):return x['delta2k']>=160 or x['cp']>=40
def serious(x):return x['delta2k']>=160 and x['cp']>=20
def uniform(i,k):return hashlib.sha256(f'sage1912:{i}:{k}'.encode()).hexdigest()
def select(i,rows):
    flagged_rows=[r['ply'] for r in rows if 'gap' in r and flagged(r['gap'])]
    pool=[r['ply'] for r in rows if 'gap' in r and not flagged(r['gap'])]
    return dict(flagged=flagged_rows,control=min(pool,key=lambda k:uniform(i,k)) if pool else None,unflagged=len(pool))
def path(mode,i):return RAW/mode/f'{i:03}.json.gz'
def pair(eng,b,a,p,cap):
    assert a!=p
    return {u:query(eng,b,cap,u) for u in sorted((a,p))}
def collect(eng,g,mode,chosen):
    i=g['round']
    rows=[]
    if mode=='deep':
        base=unpack(path('scan',i));sel=chosen[str(i)]
        assert sel==select(i,base['rows'])
        focus=set(sel['flagged']+[sel['control']])
        lookup={v['ply']:v for v in base['rows']}
    for b,d in roots(g):
        k=d['ply'];p=d['move']
        if mode=='deep' and k not in focus:continue
        row=dict(ply=k,played=p)
        if mode=='scan':
            v=query(eng,b,NOM)
            a=v['trace'][-1]['pv'][0]
            row['nomination']=v
        else:
            a=lookup[k]['alt']
            assert a!=p
            row['control']=k==sel['control']
        row['alt']=a
        if a!=p:
            vals=pair(eng,b,a,p,PRICE if mode=='scan' else DEEP)
            row.update(values=vals,gap=diff(vals,a,p))
        rows.append(row)
    return rows
def lane(mode,cpu):
    screen.config(cpu)
    assert read(R/'lock2.json')==ck()
    games=read(R/'games.json')
    chosen=read(R/'selected.json') if mode=='deep' else None
    digest=sha(R/'lock2.json')
    with screen.grader(cpu) as eng:
        print(now(),cpu,eng.id,flush=True)
        for g in games[CPUS.index(cpu)::6]:
            i=g['round'];dest=path(mode,i)
            if dest.exists():
                old=unpack(dest)
                original=read(R/'correction.json')
                if mode=='scan' and str(i) in original['kept']:
                    assert sha(dest)==original['kept'][str(i)]
                    expected=original['old']
                else:expected=digest
                assert old['round']==i and old['lock']==expected and old['mode']==mode and old['cpu']==cpu
                continue
            begin=time.monotonic()
            print(now(),mode,i,'start',flush=True)
            rows=collect(eng,g,mode,chosen)
            pack(dest,dict(round=i,lock=digest,mode=mode,cpu=cpu,rows=rows,
                selection=sha(R/'selected.json') if mode=='deep' else None))
            print(now(),mode,i,len(rows),sum('gap' in r for r in rows),round(time.monotonic()-begin,2),flush=True)
def run(mode):
    logs=[];jobs=[]
    (RAW/mode).mkdir(exist_ok=True)
    print(now(),mode,'launch',flush=True)
    with contextlib.ExitStack() as stack:
        for cpu in CPUS:
            if all(path(mode,i).exists() for i in range(CPUS.index(cpu)+1,361,6)):continue
            log=stack.enter_context((RAW/f'{mode}-{cpu}.log').open('a',encoding='utf8'))
            jobs.append(subprocess.Popen([sys.executable,'-B','-u',str(R/'survey2.py'),mode,str(cpu)],
                creationflags=subprocess.CREATE_NO_WINDOW,stdout=log,stderr=log))
        codes=[j.wait() for j in jobs]
    print(now(),mode,'exits',codes,flush=True)
    if any(codes):raise RuntimeError('see lane logs')
    assert ck()==read(R/'lock2.json')
    files={str(i):sha(path(mode,i)) for i in range(1,361)}
    store(R/(mode+'-files.json'),files)
@contextlib.contextmanager
def exclusive():
    import msvcrt
    with (R/'active.lock').open('a+b') as f:
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def main():
    with exclusive():
        if (R/'collected.json').exists():raise RuntimeError('already complete')
        validate();RAW.mkdir(exist_ok=True)
        store(R/'lock2.json',ck())
        run('scan')
        choices={str(i):select(i,unpack(path('scan',i))['rows']) for i in range(1,361)}
        store(R/'selected.json',choices)
        print(now(),'flagged, controls',sum(len(c['flagged']) for c in choices.values()),
              sum(c['control'] is not None for c in choices.values()),flush=True)
        run('deep')
        validate()
        store(R/'collected.json',{s:sha(R/s) for s in ['lock2.json','scan-files.json','deep-files.json','selected.json']})
        print(now(),'collected',sha(R/'collected.json'),flush=True)
if __name__=='__main__':
    assert __debug__
    if len(sys.argv)==1:main()
    else:lane(sys.argv[1],int(sys.argv[2]))
