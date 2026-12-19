"""Supplementary SF18 baseline for all frozen positions, independent of Sage outputs."""
from runner import *
import hashlib
path=ROOT/'reference'
cap=800000
def work(k):
    pin(k)
    with (path/f'{k}.jsonl').open('x') as out, chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        assert 'Stockfish 18' in e.id['name']
        e.configure({'Threads':1,'Hash':32,'UCI_ShowWDL':True})
        for case in read(ROOT/'sample.json')['cases'][(k-6)//4::2]:
            for key,p,b in boards(case):
                trace=[]
                with e.analysis(b,chess.engine.Limit(nodes=cap),game=object()) as a:
                    for row in a:
                        if not row.get('pv') or 'score' not in row or 'wdl' not in row:continue
                        if row.get('upperbound') or row.get('lowerbound'):continue
                        score=row['score'].pov(b.turn)
                        trace.append(dict(cp=score.score(mate_score=10000),mate=score.mate(),wdl=list(row['wdl'].pov(b.turn)),depth=row['depth'],nodes=row['nodes'],pv=[m.uci() for m in row['pv'][:12]]))
                assert trace
                emit(out,key=key,fen=b.fen(),trace=trace)
def verify_all():
    records=[json.loads(l) for k in (6,10) for l in (path/f'{k}.jsonl').read_text().splitlines()]
    by_key={r['key']:r for r in records}
    assert len(records)==len(by_key)==720
    for case in read(ROOT/'sample.json')['cases']:
        for key,p,b in boards(case):
            row=by_key[key]
            assert row['fen']==b.fen() and row['trace']
            for a in row['trace']:
                assert sum(a['wdl'])==1000 and a['nodes']>0
                test=b.copy(stack=False)
                for m in a['pv']:test.push_uci(m)
    print('verified',len(records))
if __name__=='__main__':
    assert sha(ROOT/'sample.json')=='51254dc2dbe9269616c6300ec576e4c0f423c29a31267cf63252a334065d4a42'
    assert sha(SF)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    if len(sys.argv)>1: work(int(sys.argv[1]))
    else:
        path.mkdir()
        t=time.monotonic()
        ps=[subprocess.Popen([sys.executable,'-B',__file__,str(k)],creationflags=subprocess.CREATE_NO_WINDOW) for k in (6,10)]
        codes=[p.wait() for p in ps]
        assert not any(codes),codes
        verify_all()
        files=[ROOT/f for f in ['reference.py','sample.py','sample.json','runner.py','setup_stage.py','PLAN.md']]+list(path.glob('*.jsonl'))
        (path/'info.json').write_text(json.dumps(dict(nodes=cap,seconds=time.monotonic()-t,engine=sha(SF),files={p.relative_to(ROOT).as_posix():sha(p) for p in files}),indent=1))

