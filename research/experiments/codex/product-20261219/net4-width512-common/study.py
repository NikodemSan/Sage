from pathlib import Path
import json,sys,os,subprocess,hashlib,random,ctypes,time
os.environ['OPENBLAS_NUM_THREADS']='1'
R=Path(__file__).resolve().parent
P=R.parent/'net4-width512-phase/Stage1'
sys.path.insert(0,str(P))
from setup_stage import read,sha,validate,CPUS,OUT,SF
from runner import boards,verify,pin,grade
import chess.engine
def lines(p):return [json.loads(l) for l in p.read_text().splitlines()]
def dump(p,data):
    with (R/p).open('x') as f:json.dump(data,f,indent=1)
def clip(x):return max(-300,min(300,x['cp']))
def value(x):return (x['wdl'][0]+x['wdl'][1]*.5)/1000.
def loss(m,grades,k):
    u,v=grades[m['R']],grades[m[k]]
    return clip(u)-clip(v),value(u)-value(v)
def large(x):return x[0]>=40 or x[1]>=.08-1e-10
def setup():
    plan=validate()
    assert sha(OUT/'SUMMARY.json')=='bc029d2b6690ebb7b6ca7ccfd4d61b5f158c62b7790ec02d4dfe3aae1c092314'
    for f,h in read(P/'reference/info.json')['files'].items():assert sha(P/f)==h
    teacher={r['key']:r for k in (6,10) for r in lines(P/f'reference/{k}.jsonl')}
    records={}
    for k in CPUS:
        meta,rows=verify(k,plan)
        assert meta==read(OUT/f'cpu{k}/verification.json')
        for r in rows:
            t=teacher[r['key']]
            assert t['fen']==r['fen']
            m={a:c['move'] for a,c in r['choices'].items()}
            m['R']=t['trace'][-1]['pv'][0]
            keep=sorted(set(m.values()))
            need=sorted(set(keep)-set(r['grades'])) if len(keep)>1 else []
            records[r['id']]=dict(i=r['id'],fen=r['fen'],m=m,agree=m['B']==m['C'],pieces=r['pieces'],prior=r['grades'],
                need=need,leaders={a:[it['move'] for it in v['info']['iterations']] for a,v in r['choices'].items()})
    data=[records[i] for i in range(720)]
    assert sum(r['agree'] for r in data)==536
    dump('cases.json',data)
    dump('source.json',dict(engine=sha(SF),plan=sha(OUT/'plan.json'),reference=sha(P/'reference/info.json'),cases=sha(R/'cases.json'),code=sha(R/'study.py'),design=sha(R/'PLAN.md')))
def work(cap,k):
    pin(k)
    todo=read(R/'cases.json') if cap==800000 else read(R/'selected.json')
    todo=[a for a in todo if a['need']][k//2::6]
    games=read(P/'sample.json')['cases']
    with (R/f'{cap}-{k}.jsonl').open('x') as out,chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        assert 'Stockfish 18' in e.id['name']
        e.configure({'Threads':1,'Hash':32,'UCI_ShowWDL':True})
        for a in todo:
            _,_,b=next(boards(games[a['i']]))
            assert b.fen()==a['fen']
            v={m:grade(e,b,m,cap) for m in a['need']}
            print(json.dumps(dict(i=a['i'],fen=b.fen(),v=v)),file=out,flush=True)
def many(cap):
    ps=[subprocess.Popen([sys.executable,'-B',__file__,str(cap),str(k)],creationflags=subprocess.CREATE_NO_WINDOW) for k in CPUS]
    codes=[p.wait() for p in ps]
    assert not any(codes),codes
def collect(cap):
    cases=read(R/('cases.json' if cap==800000 else 'selected.json'))
    q={a['i']:a for a in cases}
    found=set()
    for k in CPUS:
        for r in lines(R/f'{cap}-{k}.jsonl'):
            i=r['i']
            a=q[i]
            assert i not in found and r['fen']==a['fen'] and sorted(r['v'])==a['need']
            found.add(i)
            for m,t in r['v'].items():
                for row in t:
                    assert row['pv'][0]==m and sum(row['wdl'])==1000 and row['nodes']>0
                    b=chess.Board(a['fen'])
                    for u in row['pv']:b.push_uci(u)
                a['prior'][m]=t[-1]
    assert found=={i for i,a in q.items() if a['need']}
    for a in cases:
        distinct=len(set(a['m'].values()))>1
        if distinct:assert set(a['prior'])==set(a['m'].values())
        a['loss']={k:loss(a['m'],a['prior'],k) if distinct else (0,0.) for k in 'BC'}
    return cases
def select(cases):
    selected=[]
    rng=random.Random(17122616)
    for g in (True,False):
        pool=[a for a in cases if a['agree']==g and len(set(a['m'].values()))>1]
        high=[a for a in pool if any(large(x) for x in a['loss'].values())]
        rest=[a for a in pool if a not in high]
        for a in high+rng.sample(rest,min(len(high),len(rest))):
            selected.append(dict(a,prior={},need=sorted(set(a['m'].values())),control=a not in high,screen=a['loss']))
        print('shared',g,'distinct',len(pool),'flagged',len(high),flush=True)
    rng.shuffle(selected)
    dump('selected.json',selected)
if __name__=='__main__':
    if len(sys.argv)>1:work(int(sys.argv[1]),int(sys.argv[2]))
    else:
        start=time.monotonic()
        setup()
        print('grading',sum(len(r['need']) for r in read(R/'cases.json')),flush=True)
        many(800000)
        cases=collect(800000)
        dump('screen.json',cases)
        select(cases)
        many(4000000)
        dump('deep.json',collect(4000000))
        print('verified',time.monotonic()-start)

