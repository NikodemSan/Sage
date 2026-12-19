"""Offline link to T9. Account for every decision, including unevaluated thirds."""
from build import read,sha,R,PRIOR,CASES,SF
from screen import check_lock,verify_record,board
from analyse import retain
from collections import Counter
import json
T9=PRIOR.parent
GOLD={'deep.json':'6ae388f049492fe87522f679e0c24e08c23838058979346e5521f1e70eba1cf0',
      'summary.json':'d61927b02b3971b61a00de8830d564a85c353e7ae621b4b1114f4371f7183e97',
      'source.json':'a6d988314d4093e433b90b01fa3609a4f23b1cb57b06ca3b2ea30020ad2d4efd'}
def lines(name):
    return [json.loads(v) for v in (R/name).read_bytes().splitlines()]
def main():
    check_lock()
    for n,h in GOLD.items():assert sha(T9/n)==h
    assert read(T9/'source.json')['engine']==sha(SF)
    v=verify_record(R/'verified.json')
    for n in ('search.jsonl','grades.jsonl'):assert v['evidence'][n]==sha(R/n)
    assert read(R/'result-hashes.json')['result.json']==sha(R/'result.json')
    stable={r['i']:r for r in read(T9/'summary.json')['B']['stable']}
    assert len(stable)==12
    grades={r['id']:r['grades'] for r in lines('grades.jsonl')}
    records=[]
    overlapping=0
    for i,(case,a,p) in enumerate(zip(read(CASES)['cases'],read(PRIOR),lines('search.jsonl'),strict=True)):
        b=board(case)
        assert case['id']==p['id']==a['i']==i and p['history']==case['history']
        assert b.fen()==p['fen']==a['fen'] and a['pieces']==p['pieces']
        ref,prev=a['m']['R'],a['m']['B']
        now=p['control']['move']
        tag='unchanged' if prev==now else ('reference' if now==ref else 'other')
        labels={}
        for u in {ref,now}:
            assert b.parse_uci(u)
            prevgrade=a['prior'].get(u)
            recent=grades.get(i,{}).get(u)
            if recent and prevgrade:
                overlapping+=1
                assert all(prevgrade[k]==recent['trace'][-1][k] for k in ('cp','wdl','depth','pv','nodes')),(i,u)
            if recent or prevgrade:
                labels[u]=dict(origin='active screen' if recent else 'T9',value=recent['trace'][-1] if recent else prevgrade)
        need=sorted({ref,now}-set(labels)) if now!=ref else []
        led=[r['depth'] for r in p['control']['iterations'] if r['move']==ref]
        if i in stable:
            assert stable[i]['ref']==ref and stable[i]['move']==prev and ref!=prev
        records.append(dict(id=i,fen=p['fen'],pieces=p['pieces'],ref=ref,prev=prev,now=now,tag=tag,
                            earlier_large=i in stable,led=led,missing=need,labels=labels))
    assert len(records)==720
    retain('links.json',records)
    def describe(rows):
        return dict(n=len(rows),tags=dict(Counter(r['tag'] for r in rows)),matches_ref=sum(r['now']==r['ref'] for r in rows),
                    reference_led_and_lost=sum(bool(r['led']) and r['ref']!=r['now'] for r in rows),
                    missing=sum(len(r['missing']) for r in rows))
    report=dict(old=GOLD,sample=sha(CASES),screen=sha(PRIOR),verified=sha(R/'verified.json'),
                links=sha(R/'links.json'),duplicates=overlapping,all=describe(records),
                previous_large=describe([r for r in records if r['earlier_large']]),
                limitation='Different search budgets. Descriptive only.')
    retain('bridge.json',report)
    print(report['all'],report['previous_large'])
if __name__=='__main__':main()
