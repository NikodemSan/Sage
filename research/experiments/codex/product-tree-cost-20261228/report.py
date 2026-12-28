"""Summarise tick counts with and without approximate marker cost."""
from pathlib import Path
import sys,statistics
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,read,doc,sha,STAGES
def run():
    both={}
    for a in ('base','trial'):
        x=read(R/(a+'.json'))
        assert x['lock']==sha(R/'frozen.json') and x['player']==a
        assert [r['slot'] for r in x['rows']]==read(R/'frozen.json')['slots']
        charge=statistics.median(x['calibration'])
        result={}
        for cut in [0,13,21]:
            rows=[r for r in x['rows'] if r['pieces']>=cut]
            co=Counter()
            for r in rows:co.update(r['counters'])
            nodes=sum(r['nodes'] for r in rows)
            stage={}
            for k in STAGES[1:]:
                calls,ticks,missed=map(sum,zip(*(r['stages'][k] for r in rows)))
                stage[k]=dict(calls=calls,excess=missed,raw=ticks,net=max(0,ticks-calls*charge))
            raw=sum(x['raw'] for x in stage.values())
            total=sum(x['net'] for x in stage.values())
            for k,b in stage.items():
                b.update(per_node=b['calls']/nodes,raw_pct=100*b['raw']/raw,pct=100*b['net']/total)
            def combined(*keys):
                return round(sum(v['pct'] for k,v in stage.items() if k.removeprefix('q_') in keys),3)
            summary=dict(network=combined('eval','push'),entry_exit=combined('entry','exit'),
                  checks_make_undo=combined('check','gives_check','make','unmake'),
                  generation=combined('gen'),order=combined('order','pick'),prune=combined('prune'),
                  hash=combined('hash'),other=combined('front','preloop','reduction','feedback','store','history'))
            assert abs(sum(summary.values())-100)<.01
            result[cut]=dict(stages=stage,counters=co,nodes=nodes,roots=len(rows),summary=summary,
                charge=charge,bulk_share=co['bulk_entries']/co['picker_entries'],net_per_node=total/nodes)
            print(a,cut,nodes,summary,'skips',round(100*result[cut]['bulk_share'],1))
        both[a]=result
    for cut,row in both['base'].items():
        b=both['trial'][cut]
        for k in ('counters','nodes','roots'):assert row[k]==b[k],k
        for k,d in row['stages'].items():
            t=b['stages'][k]
            assert d['calls']+d['excess']==t['calls']+t['excess']
    doc(R/'report.json',both)
if __name__=='__main__':run()
