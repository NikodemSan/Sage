"""Exercise verification and reporting solely on synthetic choices in a temp folder."""
from pathlib import Path
import copy, json, itertools, shutil, tempfile, collections, contextlib, sys
from setup_stage import ROOT, OUT, ENG, CPUS, ARMS, WEIGHTS, validate, read, sha
from runner import check_budget, boards, cases, emit, verify
from report import summarize
import numpy as np

def test():
    plan=validate()
    references=read(ROOT/'reference.json')
    first=references['0-0']
    bad=copy.deepcopy(first['control'])
    bad['info']['stats']['nodes']=first['cap']-1
    bad['info']['stats']['stop']=1
    try:check_budget(dict(B=first['control'],C=bad,T=first['timed']),first)
    except AssertionError:pass
    else:raise RuntimeError('Invalid node budget accepted')
    for a in ARMS:
        with np.load(ENG/(a+'.npz'),allow_pickle=False) as z:
            w=512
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
                        ref=references[key]
                        choices={a:copy.deepcopy(ref['control']) for a in p['order'] if a!='A'}
                        choices['T']=ref['timed']
                        m=choices['B']['move']
                        n=next(v.uci() for v in b.legal_moves if v.uci()!=m)
                        if i%2:
                            item=choices['C']
                            item['move']=n
                            item['info']['iterations'][-1]['move']=n
                            item['info']['stats'].update(nodes=ref['cap'],stop=1)
                        emit(stream,key=key,fen=p['fen'],cap=ref['cap'],choices=choices)
                        moves=sorted({r['move'] for r in choices.values()})
                        if len(moves)>1:
                            emit(grades,key=key,lines={u:[dict(pv=[u],nodes=800000,depth=15,
                                 cp=10 if u==n else 0,wdl=[50,900,50])] for u in moves})
            assert len(orders)==6 and set(orders.values())=={20}
            check,_=verify(cpu,plan,out)
            (lane/'verification.json').write_text(json.dumps(check))
        summary=summarize(plan,out)
        json.dumps(summary,allow_nan=False)
        assert summary['both_hit_cap']==718 and summary['graded_positions']>=360
        assert summary['contrasts']['C-B']['cp']['mean']==5
        assert len((out/'decisions.csv').read_text().splitlines())==2161
        p=out/'cpu0/grades.jsonl'
        p.write_text('\n'.join(p.read_text().splitlines()[:-1]))
        try:verify(0,plan,out)
        except (AssertionError,StopIteration):pass
        else:raise RuntimeError('Truncated grade stream accepted')
    assert not any(k in sys.modules for k in ['zengine','zsearch','zboard'])
    print('All 720 positions replayed. Synthetic six-lane verification, reporting and truncation checks passed.')
if __name__=='__main__':test()
