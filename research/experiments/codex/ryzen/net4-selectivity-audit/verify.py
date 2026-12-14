from signalcheck import *
from outcome import analyze
import chess
def deep_results(rows):
    plan=read(R/'deep.json')
    deep={};repeat=0
    for lane in plan['lanes']:
        for j,m in lane:
            r=read(R/f'deep/{j}-{m}.json')
            repeat+=int(r['repeat'])
            deep.setdefault(j,{})[m]=r['scores']
    out=dict(repeat=repeat,positions={},moves=sum(len(v) for v in deep.values()))
    for j,grades in deep.items():
        comp={}
        for r in rows:
            if r['j']!=j or not r['changed'] or r['group']!='target':continue
            def score(d,m):
                w,t,l=grades[m][str(d)]['wdl']
                return 2*w+t
            diff=[(score(d,r['move'])-score(d,r['ref']))/20 for d in [20,22,24,26]]
            comp[r['ref']+'-'+r['move']]=diff
        out['positions'][str(j)]=comp
    return out
def verify():
    for name in ['freeze.json','root-freeze.json']:
        for path,h in read(R/name).items():assert sha(R/path)==h
    assert calc()==read(R/'counts.json')
    assert analyze_signal()==read(R/'signal.json')
    rows,out,by=analyze()
    assert rows==read(R/'decisions.json') and out==read(R/'summary.json')
    assert {str(k):v for k,v in by.items()}==read(R/'positions.json')
    checked=0
    for folder in ['grades','deep']:
        for f in (R/folder).glob('*.json'):
            item=read(f)
            j=int(f.stem.split('-')[0])
            group=item['scores'] if folder=='grades' else {f.stem.split('-')[-1]:item['scores']}
            for move,scores in group.items():
                for d,v in scores.items():
                    b=chess.Board()
                    for u in CASES[j]['moves']:b.push_uci(u)
                    assert b.fen()==CASES[j]['fen'] and move==v['pv'][0] and sum(v['wdl'])==1000
                    for u in v['pv']:b.push_uci(u)
                    checked+=1
    report=deep_results(rows)
    report['verifiedPVs']=checked
    report['totals']={k:sum(c[k]for c in map(read,(R/'raw').glob('*.json')))for k in ['early','natural','eligible','probes']}
    report['versions']=read(R/'raw/000.json')['versions']
    report['unchanged']=sum(r['retained'] and r['delta22']==0 for r in rows if r['group']=='target')
    return report
if __name__=='__main__':
    a=verify()
    if (R/'verified.json').exists():assert read(R/'verified.json')==a
    else:save(R/'verified.json',a)
    if (R/'manifest.json').exists():
        for f,h in read(R/'manifest.json').items():assert sha(R/f)==h
    print(a)
