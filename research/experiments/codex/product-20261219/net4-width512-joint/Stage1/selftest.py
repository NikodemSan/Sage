"""Exercise verification and reporting solely on synthetic choices in a temp folder."""
from pathlib import Path
import json, itertools, shutil, tempfile, collections, contextlib, sys
from setup_stage import ROOT, OUT, ENG, CPUS, ARMS, WEIGHTS, validate, read, sha
from runner import boards, cases, emit, verify
from report import summarize
import numpy as np

def test():
    plan=validate()
    for a in ARMS:
        with np.load(ENG/(a+'.npz'),allow_pickle=False) as z:
            w=256 if a=='A' else 512
            assert z['w1'].shape==(6145,w) and z['w2'].size==8*(2*w+1)
            assert ('j1' in z)==(a=='C')
            if a=='C':
                assert z['j1'].shape==(8,3,1024) and z['j2'].shape==(8,16,3)
                assert z['j3'].shape==(8,16) and np.any(z['j3'])
            assert z['b1'].shape==(w,) and np.array_equal(z['w1'][-1],z['b1'])
    assert not (OUT/'job-status.json').exists()
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)
        shutil.copyfile(OUT/'plan.json',out/'plan.json')
        for cpu in CPUS:
            lane=out/f'cpu{cpu}'
            lane.mkdir()
            orders=collections.Counter()
            with (lane/'search.jsonl').open('x') as stream,(lane/'grades.jsonl').open('x') as grades:
                emit(stream,cpu=cpu,plan=sha(out/'plan.json'))
                for case in cases(cpu):
                    assert sum(p['ply']%2 for p in case['picks'])==3
                    for i,(key,p,b) in enumerate(boards(case)):
                        orders[p['order']]+=1
                        m,n=[v.uci() for v in itertools.islice(b.legal_moves,2)]
                        choices={}
                        for a in p['order']:
                            u=n if a=='C' and i%2 else m
                            it=dict(depth=1,move=u,nodes=20)
                            info=dict(depth=1,score_cp=0,forced_move=False,fallback=False,iterations=[it],
                                partial_iteration_used=False,stats=dict(nodes=20,stop=1),anti_repeat=dict(triggered=False))
                            choices[a]=dict(move=u,cp=0,depth=1,ns=2000000000,info=info)
                        emit(stream,key=key,fen=p['fen'],choices=choices)
                        if i%2:
                            emit(grades,key=key,lines={u:[dict(pv=[u],nodes=800000,depth=15,
                                 cp=10 if u==n else 0,wdl=[50,900,50])] for u in sorted([m,n])})
            assert len(orders)==6 and set(orders.values())=={20}
            check,_=verify(cpu,plan,out)
            (lane/'verification.json').write_text(json.dumps(check))
        summary=summarize(plan,out)
        json.dumps(summary,allow_nan=False)
        assert summary['timing_passed'] and summary['graded_positions']==360
        assert summary['contrasts']['C-B']['cp']['mean']==5
        assert summary['contrasts']['C-A']['cp']['mean']==5
        assert summary['contrasts']['B-A']['cp']['mean']==0
        assert len((out/'decisions.csv').read_text().splitlines())==2161
        p=out/'cpu0/grades.jsonl'
        p.write_text('\n'.join(p.read_text().splitlines()[:-1]))
        try:verify(0,plan,out)
        except (AssertionError,StopIteration):pass
        else:raise RuntimeError('Truncated grade stream accepted')
    assert not any(k in sys.modules for k in ['zengine','zsearch','zboard'])
    print('All 720 positions replayed. Synthetic six-lane verification, reporting and truncation checks passed.')
if __name__=='__main__':test()
