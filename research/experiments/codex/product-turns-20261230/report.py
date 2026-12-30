"""Recount verified prefix replays and teacher judgments from archived evidence, without a search."""
from pathlib import Path
import collections,csv,io,statistics,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inputs import R,RAW,archive,load,sha,read,save,store,lock,split
from replay import path,need,observed,DEEP

def metric(val,u):
    record=val[u]
    x=record['trace'][-1]
    assert record['max_nodes']>=DEEP or x['mate'] is not None or x['depth']==245
    w,d,l=x['wdl']
    assert w+d+l==1000 and x['pv'][0]==u
    return 2*w+d,max(-300,min(300,x['cp']))

def summary(rows):
    return dict(n=len(rows),games=len({r['game'] for r in rows}),changes=sum(r['changed'] for r in rows),
        helpful=sum(r['direction']>0 for r in rows),harmful=sum(r['direction']<0 for r in rows),
        positive=sum(r['gain']>0 for r in rows),negative=sum(r['gain']<0 for r in rows),
        cp=sum(r['cp'] for r in rows),expected=sum(r['gain'] for r in rows)/2000,
        depthGain=statistics.median([r['d2']-r['depth'] for r in rows]) if rows else None,
        previousPV=sum(r['expected']==1 for r in rows),partial=sum(r['partial'] for r in rows))
def main():
    assert __debug__
    cfg=read(R/'lock.json')
    assert cfg['scripts']==lock()
    bins,cost=split()
    assert cfg['assignments']==bins and cfg['nodes']==cost
    stamp=sha(R/'lock.json')
    receipts=read(R/'hashes.json')
    assert {p.name:sha(p) for p in RAW.glob('*.json.gz')}==receipts and len(receipts)==570
    files,histories=archive()
    assert files==cfg['source']
    jobs=read(R/'targets.json')['jobs']
    rows=[]
    count=collections.Counter()
    mismatch={}
    unobserved=[]
    totals=collections.Counter()
    pair={}
    for j in jobs:
        name=j['id']
        a=load(path(name))
        b=load(path(name,'grade'))
        assert a['id']==b['id']==name and a['lock']==b['lock']==stamp and b['source']==sha(path(name))
        assert a['cpu']==b['cpu'] and name in bins[str(a['cpu'])]
        moves=histories[name]
        plan={x['ply']:x for x in j['points']}
        history=[d for d in moves if d['ours'] and d['ply']<=j['max'] and not d['tablebase']]
        if a['problem']:
            mismatch[name]=a['problem']
            assert not a['prefix'][-1]['same'] and a['prefix'][-1]['ply']==a['problem']['ply']
        else:assert len(a['prefix'])==len(history)
        visited=set()
        assessed=set()
        prev=None
        for d,row in zip(history,a['prefix'],strict=False):
            k=d['ply']
            assert k==row['ply']
            orig=row['original']
            assert row['same']==(observed(d)==orig['result'] and not orig['rescue'])
            if not row['same']:
                assert a['problem']['ply']==k
                break
            assert len(orig['seq'])==d['depth']
            count['prefix']+=1
            count['prefixNodes']+=d['nodes']
            if j['all'] and d['depth']:
                count['sample']+=1
                count['shorterScored']+=int('modeled' in row)
                count['modeled']+=row.get('modeled',False)
                count['boost']+=row['boost']
                totals['modeledMs']+=d['ms']*row.get('modeled',False)
                totals['otherMs']+=d['ms']*(not row['boost'])
                totals['otherCut']+=(d['ms']-row['price'])*(not row['boost'])
                totals['extra']+=(row['price']-d['ms'])*row['boost']
            vals=b['trace'].get(str(k),{})
            assert set(vals)==need(row)
            if vals:
                assessed.add(str(k))
                count['changedTurns']+=1
                count['prices']+=len(vals)
                count['teacherNodes']+=sum(t['max_nodes'] for t in vals.values())
            expect=-1
            if prev and prev['ply']==k-2:
                pv=prev['original']['pv']
                if len(pv)>1:expect=int(pv[1]==moves[k-17]['move'])
            prev=row
            def record(role,u,depth,part):
                old=d['move']
                cp=gain=direction=0
                if u!=old:
                    v,s=metric(vals,u)
                    w,t=metric(vals,old)
                    gain,cp=v-w,s-t
                    direction=int(gain>=160 and cp>=20)-int(gain<=-160 and cp<=-20)
                group,_,idx=role.partition('@')
                rows.append(dict(game=name,ply=k,group=group,index=idx,previous=moves[k-18]['score_cp'] if k>=18 else None,
                    current=d['score_cp'],depth=d['depth'],old=old,move=u,d2=depth,partial=int(part),changed=int(old!=u),
                    expected=expect,cp=cp,gain=gain,direction=direction))
                if idx:pair.setdefault(int(idx),set()).add(group)
            if row['donor']:
                other=row['donor']
                assert row['modeled'] and other['depth']<d['depth'] and orig['seq'][other['depth']-1][0]==other['move']
                record('shorter',other['move'],other['depth'],False)
            if k in plan:
                visited.add(k)
                point=plan[k]
                assert orig['result']['move']==point['move'] and orig['result']['nodes']==point['n']
                assert set(map(int,row['alternatives']))==set([point['cap'],point['triple']])-{0}
                for key,q in row['alternatives'].items():
                    assert q['generation']==orig['generation'] and q['seq'][:d['depth']]==orig['seq']
                    assert d['nodes']<=q['result']['nodes']<=q['cap']==int(key)
                    count['forks']+=1
                    count['forkNodes']+=q['result']['nodes']
                for role in point['roles']:
                    cap=point['triple' if '@' in role else 'cap']
                    q=row['alternatives'][str(cap)]
                    if q['rescue']:
                        unobserved.append([name,k,role,'alternative rescue'])
                        continue
                    record(role,q['result']['move'],q['result']['depth'],q['partial'])
            else:assert not row['alternatives']
        assert set(b['trace'])==assessed
        for k in sorted(set(plan)-visited):
            assert a['problem'] and a['problem']['ply']<=k
            for role in plan[k]['roles']:unobserved.append([name,k,role,'prefix'])
        count['targetTurns']+=len(visited)
    groups=sorted({r['group'] for r in rows})
    complete={i for i,v in pair.items() if len(v)==4}
    details={}
    for group in groups:
        xs=[r for r in rows if r['group']==group]
        details[group]=dict(all=summary(xs),
            pvReply=summary([r for r in xs if r['expected']==1]),
            surprise=summary([r for r in xs if r['expected']==0]),
            runtime=summary([r for r in xs if r['game'].startswith('runtime/')]),
            policy=summary([r for r in xs if r['game'].startswith('policy/')]),
            complete=summary([r for r in xs if r['index'] and int(r['index']) in complete]))
        print(group,details[group]['all'])
    print('Counters',dict(count),'omissions',len(unobserved),'mismatches',len(mismatch))
    data=dict(lock=stamp,hashes=sha(R/'hashes.json'),counter=dict(count),totals=dict(totals),mismatch=mismatch,
              complete=len(complete),excluded=unobserved,groups=details)
    save(R/'readout.json',data)
    buffer=io.StringIO()
    wr=csv.DictWriter(buffer,fieldnames=list(rows[0]),delimiter='\t',lineterminator='\n')
    wr.writeheader()
    wr.writerows(rows)
    store(R/'decisions.tsv',buffer.getvalue().encode())
if __name__=='__main__':main()
