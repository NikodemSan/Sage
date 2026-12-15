"""Replay both forced roots with streamed UCI score records. Track actual final bounds separately from merged flags."""
from screen import *
def check(n):
    import chess,chess.engine
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    assert kernel.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<cpus[n]))
    items=read(H/f'lane-{n}.json')['records']
    rows=read(R/'test.json')
    results=[]
    with chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW) as e:
        e.configure({'Threads':1,'Hash':32})
        for r in items:
            i=r['index']
            if r['pin']['move']==r['new']['move']:continue
            b=chess.Board(rows[i]['fen'])
            item=dict(index=i)
            for a in ['pin','new']:
                m=b.parse_uci(r[a]['move'])
                seen=[]
                with e.analysis(b,chess.engine.Limit(nodes=plan['judge_nodes']),game=(i,a),root_moves=[m]) as stream:
                    for q in stream:
                        if 'score' not in q:continue
                        assert q['pv'][0]==m
                        seen.append(dict(score=q['score'].relative.score(mate_score=32000),depth=q['depth'],nodes=q['nodes'],
                          bound='upper' if q.get('upperbound') else 'lower' if q.get('lowerbound') else None))
                item[a]=dict(last=seen[-1],exact=next(z for z in reversed(seen) if not z['bound']),reported=r[a]['judge'])
            results.append(item)
    (H/f'stream-{n}.json').write_text(json.dumps(results,indent=1))
if __name__=='__main__':
    validate()
    if len(sys.argv)>1:check(int(sys.argv[1]))
    else:
        pool=[subprocess.Popen([sys.executable,'-B',__file__,str(i)]) for i in range(len(cpus))]
        assert not any([p.wait() for p in pool])
        from analyse import ci
        import numpy as np
        results=sum([read(H/f'stream-{n}.json') for n in range(len(cpus))],[])
        assert len(results)==read(H/'search.json')['changed']
        diff=np.zeros(837)
        for r in results:
            def val(a):return max(-500,min(500,r[a]['exact']['score']))
            diff[r['index']]=val('new')-val('pin')
        out=dict(scores=2*len(results),changed_score=sum(r[a]['last']['score']!=r[a]['reported'] for r in results for a in ('pin','new')),
          true_bounds=sum(bool(r[a]['last']['bound']) for r in results for a in ('pin','new')),
          last_unbounded_delta=ci(diff),better20=int((diff>20).sum()),worse20=int((diff< -20).sum()))
        (H/'stream-check.json').write_text(json.dumps(out,indent=2))
        print(out)
