"""Six independent workers. Rehydrate every line and clear SF for each node budget."""
from pathlib import Path
import os,sys,subprocess,hashlib,json,ctypes,time
import chess,chess.engine
R=Path(__file__).resolve().parent
D=R.parent
SF=D/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
BUDGETS=(5000,120000,500000)
def sha(f):
    with f.open('rb') as w:return hashlib.file_digest(w,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def save(f,x):
    src=(json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    if f.exists():assert f.read_bytes()==src
    else:
        t=f.with_suffix('.partial')
        with t.open('wb') as w:
            w.write(src);w.flush();os.fsync(w.fileno())
        t.rename(f)
def pause():
    if (R/'pause.request').exists():raise SystemExit(60)
def pin(cpu):
    p=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetPriorityClass(p,0x4000)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(p,1<<cpu)
def check():
    assert __debug__ and sys.version_info[:3]==(3,14,2) and chess.__version__=='1.11.2'
    assert sha(R/'verified.json')=='190603edc8a50eb5d72969e0e9452b4c6d92aea20cbf0627ac7e78e85fc457d6'
    v=read(R/'verified.json')
    assert sha(R/'probe.json')==v['probe'] and sha(R/'verify_pv.py')==v['script'] and sha(R/'selected.json')==v['selected']
    assert sha(SF)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    return dict(budgets=list(BUDGETS),workers=6,threads=1,hash_mib=32,history=True,
        probe=v['probe'],verification=sha(R/'verified.json'),grader=sha(Path(__file__)),engine=sha(SF),
        python=sys.version,chess=chess.__version__,options='fresh new game, default other options')
def analyse(e,b,n):
    x=None
    with e.analysis(b,chess.engine.Limit(nodes=n),game=object()) as stream:
        for info in stream:
            if 'score' in info:x=info
    assert x is not None
    s=x['score'].relative
    assert x['nodes']>0 and not (x.get('lowerbound') and x.get('upperbound'))
    seq=[m.uci() for m in x.get('pv',[])]
    f=b.copy()
    for move in seq:
        assert f.push_uci(move)
    return dict(budget=n,lower=bool(x.get('lowerbound')),upper=bool(x.get('upperbound')),cp=s.score(mate_score=30000),mate=s.mate(),nodes=x['nodes'],depth=x['depth'],pv=seq)
def work(k):
    assert 0<=k<6
    pin(2*k)
    assert check()==read(R/'teacher2.json')
    plan=sha(R/'teacher2.json')
    rows=read(R/'probe.json')
    with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        assert 'Stockfish 18' in e.id['name']
        e.configure({'Threads':1,'Hash':32})
        e.ping()
        print('ready',k,e.id['name'],e.transport.get_pid(),flush=True)
        for i in range(k,len(rows),6):
            pause()
            row=rows[i]
            assert i==row['id']
            out=R/f'raw/{i:04d}.json'
            if out.exists():
                prev=read(out)
                assert prev['id']==i and len(prev['lines'])==2
                if i==2:
                    assert sha(out)=='d97fbdc6c542a94d5fb87dca158426953916b7f8ddc63bc2930c44c7ec928794'
                    assert prev['plan']==sha(R/'teacher.json')=='b4b50d1816b4ff8d85f6c21ead06e1f70b21a54c61a1a5c20f4aba29f570799f'
                    assert sha(R/'grade_pv.py')==read(R/'teacher.json')['grader']
                else: assert prev['plan']==plan
                continue
            data=[]
            for t in row['lines']:
                b=chess.Board(row['fen'])
                for move in t['moves']:b.push_uci(move)
                assert b.fen(en_passant='fen')==t['fen'] and b.turn==row['white'] and len(b.move_stack)==row['plies']
                data.append([analyse(e,b,n) for n in BUDGETS])
            save(out,dict(id=i,plan=plan,lines=data))
        print('complete',k,flush=True)
def main():
    pin(11);pause()
    plan=check()
    save(R/'teacher2.json',plan)
    (R/'raw').mkdir(exist_ok=True)
    start=time.time()
    jobs=[]
    for k in range(6):
        with (R/f'workerV2-{k}.log').open('ab') as w:
            jobs.append(subprocess.Popen([sys.executable,'-B',__file__,str(k)],cwd=R,
                stdout=w,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW))
    codes=[j.wait() for j in jobs]
    assert not any(codes),codes
    files={f.name:sha(f) for f in sorted((R/'raw').glob('*.json'))}
    assert set(files)=={f'{i:04d}.json' for i in range(1536)} and plan==check()
    save(R/'complete.json',dict(plan=sha(R/'teacher2.json'),raw=files))
    print('complete',len(files),sha(R/'complete.json'),round(time.time()-start,2))
if __name__=='__main__':
    if len(sys.argv)==1:main()
    else:work(int(sys.argv[1]))
