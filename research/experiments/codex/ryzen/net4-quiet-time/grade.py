"""Unrestricted and forced reference searches for all decision disagreements."""
import chess,chess.engine,sys,subprocess,concurrent.futures
from bench import ROOT,sha,read,write,CPUS,ARMS,arm_for,pin
SF=ROOT.parent/'net4-search-scaling-inputs'/'stockfish'/'stockfish-windows-x86-64-avx2.exe'
def pairs():
    p=read('plan.json')
    assert p['timed_cases_sha256']==sha(ROOT/'timed-cases.json')
    out={};digests={}
    for phase in range(4):
        for lane,cpu in enumerate(CPUS):
            name=f'raw/timed-{phase}-{lane}.json';batch=read(name);digests[name]=sha(ROOT/name)
            assert batch['plan_sha256']==sha(ROOT/'plan.json') and batch['cpu']==cpu and batch['arm']==arm_for(lane,phase)
            assert batch['phase']==phase
            for r in batch['rows']:
                i=r['index'];assert i%6==lane
                key=(i,phase//2);row=out.setdefault(key,{})
                assert batch['arm'] not in row
                row[batch['arm']]=r
    assert len(out)==288 and all(set(v)==set(ARMS) for v in out.values())
    return out,digests
def work(lane):
    p=read('plan.json')
    pin(lane)
    jobs=read('jobs.json')
    assert jobs['plan']==sha(ROOT/'plan.json') and sha(SF)==p['grade_engine']
    cases=read('timed-cases.json')
    with chess.engine.SimpleEngine.popen_uci(str(SF),cwd=SF.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for i,choices in jobs['lanes'][lane]:
            b=chess.Board();c=cases[i]
            for m in c['moves']:b.push_uci(m)
            assert b.fen()==c['fen']
            def grade(m=None):
                sf.configure({'Clear Hash':None})
                result={}
                with sf.analysis(b,chess.engine.Limit(depth=22),root_moves=[chess.Move.from_uci(m)] if m else None) as stream:
                    for row in stream:
                        d=row.get('depth')
                        if d not in (20,22) or not row.get('pv') or row.get('lowerbound') or row.get('upperbound'):continue
                        pv=[v.uci() for v in row['pv']]
                        assert not m or pv[0]==m
                        score=row['score'].pov(b.turn)
                        result[d]=dict(cp=score.score(mate_score=10000),mate=score.mate(),nodes=row['nodes'],pv=pv)
                assert set(result)=={20,22}
                return result
            ref=grade();scores={m:grade(m) for m in sorted(set(choices+[ref[22]['pv'][0]]))}
            write(f'raw/grade-{i}.json',dict(game=c['game'],index=i,lane=lane,engine=sf.id,plan=sha(ROOT/'jobs.json'),ref=ref,scores=scores))
if __name__=='__main__':
    p=read('plan.json')
    assert all(sha(ROOT/k)==v for k,v in p['scripts'].items())
    if len(sys.argv)>1:work(int(sys.argv[1]))
    else:
        rows,inputs=pairs()
        disagreement={i for (i,rep),v in rows.items() if v['pin']['move']!=v['candidate']['move']}
        lanes=[[] for _ in CPUS]
        for j,i in enumerate(sorted(disagreement)):
            choices=sorted({rows[i,r][a]['move'] for a in ARMS for r in (0,1)})
            lanes[j%6].append((i,choices))
        print(len(disagreement),'positions to grade',flush=True)
        write('jobs.json',dict(plan=sha(ROOT/'plan.json'),batches=inputs,lanes=lanes))
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))

