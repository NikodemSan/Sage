"""Render all attempted cases, including failures, and describe the 19 late crowded first events."""
from inventory import R,read,sha,store
from collections import Counter
import io,csv
def summarize(rows):
    return dict(n=len(rows),changed=sum(q['changed'] for q in rows),
        recovered=sum(q['recovered'] for q in rows),reversed=sum(q['reversed'] for q in rows),
        alt_picked=sum(q['alt_picked'] for q in rows),alt_ever_led=sum(q['alt_ever_led'] for q in rows),
        last4=sum(q['last4'] for q in rows),stable=sum(q['stable_iterations']>=4 for q in rows),
        partial=sum(q['partial'] for q in rows),hard=sum(q['hard'] for q in rows),
        delta_expected=sum(q['change'] for q in rows),delta_cp=sum(q['cp'] for q in rows),
        added_nodes=sum(q['extra_nodes'] for q in rows))
def run():
    x=read(R/'extended.json');t=read(R/'targets.json')
    rows=x['prices'];errs=x['excluded']
    assert sha(R/'extended.json')==read(R/'extended-summary.json')['results']
    prices={(q['round'],q['ply']):q for q in rows}
    errors={(q['round'],q['ply']):q for q in errs}
    assert len(prices)+len(errors)==len(rows)+len(errs)==130 and not prices.keys()&errors.keys()
    d={(r['round'],r['decision']['ply']):r for r in read(R/'decisions.json')}
    late={int(i) for i,p in t.items() if d[int(i),p['event']]['decision']['pc']>=21 and d[int(i),p['event']]['decision']['own']>20}
    assert len(late)==read(R/'material-cost.json')['high_late']['first']==19
    buf=io.StringIO();w=csv.writer(buf,delimiter='\t',lineterminator='\n')
    w.writerow('round role ply subset game_score pieces own before_ms elapsed_ms played alternative chosen depth extra_depth nodes extra_nodes recovered reversed change_expected change_cp alt_ever_led alt_last4 stable_iterations hard partial status fen'.split())
    for i,slots in sorted(t.items(),key=lambda x:int(x[0])):
        i=int(i)
        for role,k in slots.items():
            root=d[i,k];old=root['decision'];q=prices.get((i,k))
            a=[i,role,k,'late_many' if i in late else 'rest',root['score'],old['pc'],old['own'],round(old['before_ms'],3),round(old['elapsed_ms'],3),old['move'],root['alt']]
            if q is not None:
                assert q['role']==role and q['old']['move']==old['move'] and q['alt']==root['alt']
                b=[q['new']['move'],old['depth'],q['new']['depth']-old['depth'],old['nodes'],q['extra_nodes']]+[q[j] for j in ['recovered','reversed','change','cp','alt_ever_led','last4','stable_iterations','hard','partial']]+['verified']
            else:
                assert errors[i,k]['role']==role
                b=['']*14+['excluded']
            assert len(a+b)==26
            w.writerow(a+b+[old['fen']])
    result={}
    for role in ['event','control']:
        for name,where in [('all',lambda q:True),('late_many',lambda q:q['round'] in late),('rest',lambda q:q['round'] not in late)]:
            result[role+'_'+name]=summarize([q for q in rows if q['role']==role and where(q)])
    for key in ['event_all','control_all','event_late_many','control_late_many']:print(key,result[key])
    out=R/'replays.tsv'
    if out.exists():assert out.read_bytes()==buf.getvalue().encode()
    else:out.write_bytes(buf.getvalue().encode())
    store(R/'replay-groups.json',dict(groups=result,rounds=sorted(late),script=sha(R/'replay_table.py'),
        files={k:sha(R/k) for k in ('material-cost.json','extended.json','targets.json','decisions.json','replays.tsv')}))
if __name__=='__main__':run()
