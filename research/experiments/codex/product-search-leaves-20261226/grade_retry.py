"""Retain the actual node-limit score including one-sided reports, as in the child survey.
Record an additional exact-iteration sensitivity and explicit last-report flags.
No change to the trace, pair selection, node limits, or primary scoring.
"""
from build import R, SF, clean, read, save, manifest, sha
from worker import pack, unpack
from measure import evaluate, select, panels
import os, sys, subprocess, time

def lane(k):
    clean(k)
    import chess, chess.engine
    eligible=read(R/'eligible.json')
    obs=unpack(R/'observed.jsonl.gz')
    assert sha(R/'observed.jsonl.gz')==eligible['observed']
    rows=[]
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
    with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=flags) as e:
        assert 'Stockfish 18' in e.id['name']
        e.configure({'Threads':1,'Hash':32})
        save(R/f'grade-{k}.json',dict(cpu=2*k,id=e.id,threads=1,hash_mib=32,chess=chess.__version__))
        def ref(fen,n):
            b=chess.Board(fen)
            with e.analysis(b,chess.engine.Limit(nodes=n),game=object()) as source:
                reports=[v for v in source if 'score' in v]
                merged=source.info
            def rec(v):
                z=b.copy(stack=False)
                pv=[u.uci() for u in v.get('pv',[])]
                for u in pv:z.push_uci(u)
                s=v['score'].relative
                return dict(cp=s.score(mate_score=30000),mate=s.mate(),depth=v['depth'],nodes=v['nodes'],pv=pv)
            assert merged['nodes']>=n or merged['score'].relative.is_mate()
            last=reports[-1]
            assert last['score']==merged['score']
            exact=next(x for x in reversed(reports) if not x.get('upperbound') and not x.get('lowerbound'))
            bound='upper' if last.get('upperbound') else 'lower' if last.get('lowerbound') else None
            return dict(**rec(merged),bound=bound,exact=rec(exact))
        for i in eligible['indices'][k::6]:
            for j in (0,1):
                v=obs[2*i+j]
                assert v['i']==i and v['j']==j
                fen=v['leaf']['fen']
                rows.append(dict(i=i,j=j,fen=fen,lo=ref(fen,120000),hi=ref(fen,500000)))
    pack(R/f'grade-{k}.jsonl.gz',rows)

def sensitivity():
    rows=unpack(R/'comparisons.jsonl.gz')
    grades={(g['i'],g['j']):g for k in range(6) for g in unpack(R/f'grade-{k}.jsonl.gz')}
    counts={}
    for ref in ('lo','hi'):
        counts[ref]={b:sum(g[ref]['bound']==b for g in grades.values()) for b in ('upper','lower')}
        for r in rows:
            g=grades[r['i'],r['j']][ref]
            assert r['t_'+ref]==g['cp']*(-1)**r['ply']
            r['t_'+ref]=g['exact']['cp']*(-1)**r['ply']
    save(R/'sensitivity.json',dict(code=sha(R/'grade_retry.py'),bounds=counts,exact_leaf=panels(rows)))
    print('One-sided final grade counts',counts)

if __name__=='__main__':
    if len(sys.argv)>1:lane(int(sys.argv[1]))
    else:
        assert manifest()==read(R/'inputs.json')
        select()
        with (R/'running').open('x') as fp:fp.write(str(os.getpid()))
        try:
            started=time.perf_counter()
            with (R/'private-retry.log').open('a') as log:
                jobs=[subprocess.Popen([sys.executable,'-B','-u',__file__,str(k)],cwd=R,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=log,stderr=log)
                    for k in range(6) if not (R/f'grade-{k}.jsonl.gz').exists()]
                codes=[p.wait() for p in jobs]
            print(codes,round(time.perf_counter()-started,2))
            assert not any(codes) and manifest()==read(R/'inputs.json')
            evaluate()
            sensitivity()
        finally:
            (R/'running').unlink()
