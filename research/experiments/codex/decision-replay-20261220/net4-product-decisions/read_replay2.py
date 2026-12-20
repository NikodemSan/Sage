"""Re-audit the matched prefix, changes at extra nodes and independent prices."""
from collections import Counter,defaultdict
from statistics import median,mean
import chess
from counterfactual import R,read,sha,store,unpack,workspace,observed,resultfile,gradefile,OUT
from verify_survey2 import audit_line
from diagnose import phase,move_kind
def clipped(cp):return min(300,max(-300,cp))
def changes(g,d,base,more,t,price):
    first=base['observed'];last=more['observed']
    v=t['values'];alt=t['alt']
    assert first['move']==t['played']==d['move']
    assert last['nodes']<=more['cap']==(3*first['nodes']//256)*256
    assert last['nodes']>=first['nodes']
    n=len(base['sequence'])
    assert n==first['depth'] and more['sequence'][:n]==base['sequence']
    assert len(more['sequence'])==last['depth']
    assert more['generation']==base['generation']
    leads=[x['move'] for x in base['sequence']]
    picked=last['move']
    if picked==alt:final=v['alt']
    elif picked==first['move']:final=v['played']
    else:final=price
    cp=clipped(final['cp'])-clipped(v['played']['cp'])
    change=final['expect2k']-v['played']['expect2k']
    stable=0
    for mv in reversed(leads):
        if mv!=d['move']:break
        stable+=1
    return dict(round=g['round'],ply=d['ply'],role=t['role'],opening=g['opening'],score=g['score'],
        colour=g['white']=='trial',source=g['source_run'],phase=phase(d),type=move_kind(d),own=d['own'],
        early=d['own']<=20,old=first,new=last,alt=alt,extra_nodes=last['nodes']-first['nodes'],
        changed=picked!=first['move'],alt_picked=picked==alt,alt_ever_led=alt in leads,
        last4=alt in leads[-4:],stable_iterations=stable,partial=base['partial'],hard=base['stop'],
        extra_partial=more['partial'],extra_hard=more['stop'],time=d['before_ms'],spent=d['elapsed_ms'],
        soft=base['soft'],selected_gap=v['delta2k'],change=change/2000,cp=cp,recovered=change>=160 and cp>=20,
        reversed=change<=-160 and cp<=-20,third=price,deep_values=[v['played']['expect2k'],final['expect2k'],v['alt']['expect2k']])
def assess():
    profile=read(R/'replay-lock.json')
    assert workspace()==profile
    lock=sha(R/'replay-lock.json');files=read(R/'replay-files.json')
    assert len(files)==2*len(profile['targets'])
    for n,h in files.items():assert sha(OUT/n)==h
    data=read(R/'games.json');checked=0;prices=Counter();prefix_nodes=0;dropped=[];result=[]
    for cpu,ids in profile['assign'].items():
        for i in ids:
            g=data[i-1]
            assert g['round']==i
            x=unpack(resultfile(i));y=unpack(gradefile(i))
            assert x['round']==y['round']==i and x['cpu']==y['cpu']==int(cpu)
            assert x['lock']==y['lock']==lock and y['raw']==sha(resultfile(i))
            targets=profile['targets'][str(i)]
            required=max(int(k) for k in targets)
            fail=x['problem']
            prefix=iter(x['prefix']);b=chess.Board(g['fen']);broken=False
            for d in g['timeline']:
                k=d['ply']
                if k>required:break
                w=str(k)
                assert b.ply()==k
                if d['arm']=='trial' and not d['tablebase'] and not broken:
                    o=next(prefix)
                    assert k==o['ply'] and b.fen()==d['fen']
                    ok=(o['observed']==observed(d) and not o['rescue'])
                    assert o['ok']==ok
                    if ok:
                        checked+=1;prefix_nodes+=o['observed']['nodes']
                    else:
                        assert fail['ply']==k and fail['observed']==observed(d)
                        broken=True
                if d['arm']=='trial' and w in targets:
                    t=targets[w]
                    if broken:
                        dropped.append(dict(round=i,ply=k,role=t['role'],why=fail))
                    else:
                        z=x['trials'].pop(w);p=None
                        if z['rescue']:
                            dropped.append(dict(round=i,ply=k,role=t['role'],why='extra rescue'))
                        else:
                            m=z['observed']['move'];b.parse_uci(m)
                            if m not in (t['played'],t['alt']):
                                v=y['grades'].pop(w)
                                assert v['move']==m
                                q=audit_line(b,v['trace'],m,3000000,prices)
                                p=dict(cp=q['cp'],expect2k=1000+q['wdl'][0]-q['wdl'][2],pv=q['pv'],depth=q['depth'])
                            result.append(changes(g,d,o,z,t,p))
                b.push_uci(d['move'])
            assert broken==(fail is not None) and not x['trials'] and not y['grades'] and next(prefix,None) is None
    assert len(result)+len(dropped)==sum(len(m) for m in profile['targets'].values())
    return dict(checked=checked,nodes=prefix_nodes,excluded=dropped,independent_prices=prices,
                prices=sorted(result,key=lambda v:(v['round'],v['ply'])),source=sha(R/'replay-files.json'))
def summary(rows):
    if not rows:return dict(n=0)
    counts={key:sum(q[key] for q in rows) for key in
        ('changed','alt_picked','alt_ever_led','last4','hard','partial','early','recovered','reversed')}
    return dict(n=len(rows),**counts,ever_led_stable=sum(q['stable_iterations']>=4 for q in rows),
        third=sum(q['third'] is not None for q in rows),extra_nodes=sum(q['extra_nodes'] for q in rows),
        extra_ms_implied=sum(q['spent']*q['extra_nodes']/q['old']['nodes'] for q in rows),
        mean_expected=mean(q['change'] for q in rows),mean_cp=mean(q['cp'] for q in rows),
        median_expected=median(q['change'] for q in rows),losses=sum(q['change']<0 for q in rows),
        positive=sum(q['change']>0 for q in rows),median_time=median(q['spent'] for q in rows))
def main():
    a=assess()
    store(R/'extended.json',a)
    bins={}
    for role in ('event','control'):
        s=[q for q in a['prices'] if q['role']==role]
        bins[role]=dict(all=summary(s))
        for k in ('phase','score','source','alt_ever_led','early','hard','type'):
            bins[role][k]={str(x):summary([q for q in s if q[k]==x]) for x in sorted(set(q[k] for q in s))}
        for k,fn in [('stable',lambda q:q['stable_iterations']>=4),('clock',lambda q:q['time']<20000)]:
            bins[role][k]={str(x):summary([q for q in s if fn(q)==x]) for x in [False,True]}
    store(R/'extended-summary.json',dict(bins=bins,script=sha(R/'read_replay2.py'),prior=sha(R/'read_replay.py'),verifier=sha(R/'verify_survey2.py'),results=sha(R/'extended.json')))
    print(a['checked'],a['nodes'],len(a['excluded']))
    print(bins['event']['all']);print(bins['control']['all'])
if __name__=='__main__':
    assert __debug__
    main()
