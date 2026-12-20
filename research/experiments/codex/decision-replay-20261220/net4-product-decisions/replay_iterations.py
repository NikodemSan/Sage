"""Post hoc readout of recorded completed iterations. No search or hypothetical time reallocation."""
from pathlib import Path
import json,gzip,hashlib,statistics
from collections import Counter,defaultdict
from inventory import R,read,sha,store
def unpack(p):
    with gzip.open(p) as f:return json.load(f)
def main():
    inputs=['replay-lock.json','replay-files.json','extended.json','replay-groups.json','targets.json','decisions.json','replay_iterations.py']
    a=read(R/'extended.json')
    lock=read(R/'replay-lock.json')
    assert sha(R/'replay-lock.json')=='628e2432596cf740eec3e1aec1fa26030a882a3e07c34e3b9f0bd8b28e4afa06'
    path=R/'replays'
    digests=read(R/'replay-files.json')
    assert len(digests)==130
    for k,h in digests.items():assert sha(path/k)==h
    games=read(R/'games.json')
    base={(v['round'],v['decision']['ply']):v for v in read(R/'decisions.json')}
    late=set(read(R/'replay-groups.json')['rounds'])
    cases={(r['round'],r['ply']):r for r in a['prices']}
    skipped={(r['round'],r['ply']):r for r in a['excluded']}
    seen=set();results=[];c=Counter()
    for key,targets in lock['targets'].items():
        i=int(key);g=games[i-1]
        assert g['round']==i
        rp=unpack(path/f'{i:03}.json.gz')
        gp=unpack(path/f'{i:03}.grades.gz')
        assert rp['lock']==gp['lock']==sha(R/'replay-lock.json') and gp['raw']==digests[f'{i:03}.json.gz']
        entries={q['ply']:q for q in rp['prefix']}
        required=max(map(int,targets))
        mismatch=rp['problem']
        attempts=[d for d in g['timeline'] if d['arm']=='trial' and not d['tablebase'] and d['ply']<=required]
        if mismatch:
            assert mismatch['rescue']
            attempts=[d for d in attempts if d['ply']<=mismatch['ply']]
        assert [o['ply'] for o in rp['prefix']]==[d['ply'] for d in attempts]
        for z,d in zip(rp['prefix'],attempts):
            if z['ok']:
                assert z['observed']=={k:d[k] for k in ('move','nodes','score_cp','depth')}
                c['matched_calls']+=1;c['matched_nodes']+=d['nodes']
            else:assert mismatch and mismatch['ply']==d['ply'] and z['rescue']
        for k,t in targets.items():
            j=int(k);ix=(i,j);seen.add(ix)
            if ix in skipped:
                assert mismatch is not None and j>=mismatch['ply'] and k not in rp['trials']
                continue
            r=cases[ix];v=base[ix]
            orig=entries[j];other=rp['trials'][k];move=r['new']['move']
            assert orig['ok'] and not orig['rescue'] and not other['rescue']
            assert orig['observed']==r['old'] and other['observed']==r['new']
            assert orig['generation']==other['generation']
            assert orig['sequence']==other['sequence'][:len(orig['sequence'])]
            seq=other['sequence'];total=r['new']['nodes'];n=r['old']['nodes']
            assert total<=3*n and [z['depth'] for z in seq]==list(range(1,len(seq)+1))
            assert all(l['nodes']<=h['nodes'] for l,h in zip(seq,seq[1:]))
            assert orig['sequence'][-1]['nodes']==n and orig['sequence'][-1]['move']==r['old']['move']
            assert t['played']==v['decision']['move'] and t['alt']==v['alt'] and t['values']==v['second']
            same=move==r['old']['move']
            assert same==(not r['changed'])
            old=v['second']['played']
            if same:new=old
            elif move==v['alt']:new=v['second']['alt']
            else:
                q=gp['grades'][k]['trace']['trace'][-1]
                assert q['pv'][0]==move
                new=dict(cp=q['cp'],expect2k=2*q['wdl'][0]+q['wdl'][1])
            clip=lambda t:min(300,max(-300,t))
            gain=new['expect2k']-old['expect2k']
            cp=clip(new['cp'])-clip(old['cp'])
            assert gain/2000==r['change'] and cp==r['cp']
            assert r['recovered']==(gain>=160 and cp>=20) and r['reversed']==(gain<=-160 and cp<=-20)
            extra=seq[len(orig['sequence']):]
            leads=[q for q in extra if q['move']==move]
            first=leads[0]['nodes']/n if leads and not same else None
            unbroken=next((q['nodes']/n for pos,q in enumerate(extra) if all(u['move']==move for u in extra[pos:])),None) if not same else None
            if seq[-1]['move']!=move:assert other['partial']
            results.append(dict(round=i,ply=j,role=t['role'],late_group=i in late,old_nodes=n,used=total/n,
               extra_depth=len(extra),changed=not same,recovered=r['recovered'],reversed=r['reversed'],
               added_partial=other['partial'],different_from_last=seq[-1]['move']!=move,
               alt_ever_led=r['alt_ever_led'],alt_last4=r['last4'],stable=r['stable_iterations']>=4,
               final_move_original_lead=any(q['move']==move for q in orig['sequence']),
               first_final=first,unbroken_final=unbroken,delta2k=gain,delta_cp=cp,
               any_switch=any(q['move']!=r['old']['move'] for q in extra)))
    assert seen==set(cases)|set(skipped)
    assert c['matched_calls']==a['checked'] and c['matched_nodes']==a['nodes']
    def agg(xs):
        if not xs:return {}
        lead=[q['first_final'] for q in xs if q['first_final'] is not None]
        totals={k:sum(r[k] for r in xs) for k in ('changed','recovered','reversed','any_switch','added_partial','different_from_last','alt_ever_led','alt_last4','stable','final_move_original_lead')}
        return dict(n=len(xs),**totals,median_added_depth=statistics.median(q['extra_depth'] for q in xs),
                    first_median=statistics.median(lead) if lead else None,
                    thresholds={str(x):sum(v<=x for v in lead) for x in [1.25,1.5,2.,2.5,3.]})
    groups={'events':agg([r for r in results if r['role']=='event']),
            'controls':agg([r for r in results if r['role']=='control']),
            'recoveries':agg([r for r in results if r['recovered']]),
            'reversals':agg([r for r in results if r['reversed']])}
    print(c);print(groups)
    print([(q['round'],round(q['first_final'] or 0,3),round(q['unbroken_final'] or 0,3)) for q in results if q['recovered']])
    store(R/'iteration-cost.json',dict(inputs={k:sha(R/k) for k in inputs},checks=c,groups=groups,rows=results))
if __name__=='__main__':main()
