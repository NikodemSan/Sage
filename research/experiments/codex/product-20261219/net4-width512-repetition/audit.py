from pathlib import Path
import gzip,json,hashlib,subprocess,sys,ctypes,time,traceback
from collections import defaultdict,Counter
import chess,chess.engine
R=Path(__file__).resolve().parent
E=R.parent/'sage-public-research/research/experiments/codex/width512-20261216/competition/evidence'
sf=R.parent/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def key(b):return ' '.join(b.fen().split()[:4])
def prepare():
    files={}
    games=defaultdict(list)
    endings={}
    rows=[]
    for f in sorted(E.glob('cpu*/match.jsonl.gz')):
        files[f.relative_to(E).as_posix()]=sha(f)
        for l in gzip.open(f):
            r=json.loads(l)
            if r['event']=='move':
                assert not r['failure']
                games[r['pair']].append(r)
            if r['event']=='game':
                assert r['pair'] not in endings
                endings[r['pair']]=r
    assert len(games)==len(endings)==144
    assert sum(len(g) for g in games.values())==16477
    for j,g in sorted(games.items()):
        end=endings[j]
        b=chess.Board(end['fen'])
        hist=[key(b)]
        path=[]
        for r in g:
            assert key(b)==key(chess.Board(r['request']['fen'])) and r['ply']==b.ply()
            u=r['response']['move']
            path.append(u)
            b.push_uci(u)
            hist.append(key(b))
        assert len(g)==end['played']
        if end['termination']!='threefold_repetition':continue
        assert b.is_repetition(3) and hist.count(hist[-1])==3
        start=hist.index(hist[-1])
        b=chess.Board(end['fen'])
        for t,r in enumerate(g):
            if t>=start and r['engine']=='wide512' and hist[t+1] in hist[:t+1]:
                seen=Counter(hist[:t+1])
                exits=[]
                blocked=[]
                for m in list(b.legal_moves):
                    b.push(m)
                    if key(b) not in seen:
                        forced=False
                        for op in list(b.legal_moves):
                            b.push(op)
                            if seen[key(b)]>=2:forced=True
                            b.pop()
                            if forced:break
                        (blocked if forced else exits).append(m.uci())
                    b.pop()
                assert path[t] not in exits
                rows.append(dict(i=len(rows),game=j,start=end['fen'],history=path[:t],fen=b.fen(),ply=b.ply(),clock=r['before_ms'],elapsed=r['elapsed_ms'],score=r['response']['score_cp'],move=path[t],exits=exits,blocked=blocked,draw=seen[hist[t+1]]>=2))
            b.push_uci(path[t])
    assert sum(r['termination']=='threefold_repetition' for r in endings.values())==119
    (R/'sources.json').write_text(json.dumps(files,indent=1))
    (R/'cases.json').write_text(json.dumps(rows,indent=1))
    print(len(rows),len(set(r['game'] for r in rows)),sum(bool(r['exits']) for r in rows),flush=True)
def load(n):
    return sorted([json.loads(l) for f in R.glob(f'sf{n}-*.jsonl') for l in f.read_text().splitlines()],key=lambda x:x['i'])
def pool(n):
    t=time.perf_counter()
    ps=[subprocess.Popen([sys.executable,'-B',__file__,str(n),str(k)],creationflags=subprocess.CREATE_NO_WINDOW) for k in range(6)]
    codes=[p.wait() for p in ps]
    assert not any(codes),codes
    print(n,len(load(n)),round(time.perf_counter()-t,1),flush=True)
def worker(n,k):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(2*k))
    rows=json.loads((R/'cases.json').read_bytes())
    prior={} if n==120000 else {r['i']:r['exit'] for r in load(120000 if n==800000 else 800000)}
    take=[r for r in rows if r['exits'] and (not n>120000 or (r['i'] in prior and prior[r['i']]['cp']>=40))]
    with (R/f'sf{n}-{k}.jsonl').open('x') as out:
        if not take[k::6]:return
        with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as e:
            assert 'Stockfish 18' in e.id['name']
            e.configure({'Threads':1,'Hash':32})
            for r in take[k::6]:
                i=r['i']
                b=chess.Board(r['start'])
                for u in r['history']:b.push_uci(u)
                assert b.fen()==r['fen'] and not b.is_repetition(3)
                def grade(moves):
                    info=e.analyse(b,chess.engine.Limit(nodes=n),game=object(),root_moves=[b.parse_uci(m) for m in moves])
                    v=info['score'].relative
                    pv=[m.uci() for m in info['pv']]
                    assert pv[0] in moves and (info['nodes']>=n or v.is_mate())
                    return dict(cp=v.score(mate_score=30000),nodes=info['nodes'],depth=info['depth'],pv=pv)
                a=grade([prior[i]['pv'][0]] if n==3000000 else r['exits'])
                p=None if n==3000000 else ({'cp':0,'terminal':True} if r['draw'] else grade([r['move']]))
                print(json.dumps(dict(i=i,exit=a,played=p)),file=out,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:
        try:worker(int(sys.argv[1]),int(sys.argv[2]))
        except BaseException:
            (R/('failed-'+'-'.join(sys.argv[1:])+'.log')).write_text(traceback.format_exc())
            raise
    else:
        assert sha(sf)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
        prepare()
        for n in [120000,800000,3000000]:pool(n)
