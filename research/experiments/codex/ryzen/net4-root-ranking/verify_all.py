"""Offline verification of the ranking, continuation grades and reply probes."""
from validate import *
from reply import verify,board
def run():
    audit();verify()
    data=read(R/'cases.json')
    p=read(R/'child-plan.json');summary=[]
    assert all(sha(R/k)==v for k,v in p['scripts'].items())
    for arm,fs in read(R/'child-build.json')['packages'].items():
        for k,v in fs.items():
            if k.endswith('.py'):assert sha(R/'child'/arm/k)==v
    gaps={}
    for i in range(6):
        for rec in read(R/f'raw/reply-{i}.json')['rows']:
            t=rec['task']
            if t['kind']=='played' or (t['kind']=='French' and t['seq']==['c5b4']):
                gaps[t['key']]=[rec['scores'][t['ref']][d]['cp']-rec['scores'][t['sage']][d]['cp'] for d in ('20','22')]
    assert {k for k,g in gaps.items() if min(g)>=40}==set(p['prior'])
    for k,digest in p['prior'].items():
        v=read(R/f'raw/child-{k}.json');original=read(R/f'raw/{k}.json');o=original['original']
        assert v['id']==k and v['plan']==sha(R/'child-plan.json') and digest==sha(R/f'raw/{k}.json')
        check=v['check'];first=original['trace'][-1]['stages'][0]
        assert check['accepted'] and check['nodes']==o['nodes'] and o['score']==check['score'] and check['move']==o['move']
        assert check['first_nodes']==first['after'] and check['first_score']==first['score']
        b=board(data[k]);b.push_uci(o['move'])
        assert v['hits']==[i for i,x in enumerate(check['rows']) if x['move']==v['reply']]
        if not v['hits']:
            summary.append(dict(id=k,gaps=gaps[k],searched=False));continue
        j=v['hits'][0];base=check['rows'][j]
        assert base['move']==v['reply'] and v['arms']['0']['rows'][j]==base
        for m,r in v['arms'].items():
            assert r['rows'][:j]==check['rows'][:j]
            z=r['rows'][j]
            assert z['before']==base['before'] and z['move']==v['reply']
            if m!='0':assert z['actual']==z['full']
            if m=='9':assert z==v['arms']['6']['rows'][j]
            for row in r['rows']:legal(b,row['move'])
        end=v['arms']['9']
        legal(board(data[k]),end['move'])
        summary.append(dict(id=k,gaps=gaps[k],reply=v['reply'],rank=base['rank'],red=base['red'],alpha=base['alpha'],searched=True,
            scores={m:r['rows'][j]['score'] for m,r in v['arms'].items()},nodes={m:r['rows'][j]['after']-base['before'] for m,r in v['arms'].items()},
            old=o['move'],new=end['move'],complete=end['accepted'],first_score=end['first_score'],end_score=end['score'],delta_nodes=end['nodes']-o['nodes']))
    for r in summary:print(r)
    if (R/'child-summary.json').exists():assert read(R/'child-summary.json')==summary
    else:write(R/'child-summary.json',summary)
    print('PASS')
if __name__=='__main__':run()
