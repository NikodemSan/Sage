"""Locked readout across the 124 verified decisions. No new search."""
from edges import P,A,read,sha,unpack,dump,bind,examined
from collections import Counter
from statistics import mean,median
import io,csv,gzip,sys,json
LOCK='cbfcd9cdc34995085cf344079e2bd251ff925965ce185001a635951dc2003fd9'
def check():
    job=read(P/'lock.json')
    assert sha(P/'lock.json')==LOCK
    for f,h in job['versions'].items():assert sha(P/f)==h
    for f,h in job['inputs'].items():assert sha(A/f)==h
    return job
def load(job,subset=None):
    games=read(A/'games.json')
    data=read(A/'extended.json')
    assert job['excluded']==data['excluded']
    pick={(r['round'],r['ply']):r for r in data['prices']}
    assert set(pick)=={(int(i),k) for i,ks in job['targets'].items() for k in ks}
    frozen=read(A/'replay-lock.json')
    digests=read(A/'replay-files.json')
    rows=[]
    cnt=Counter()
    for i in sorted(map(int,job['targets'])):
        if subset and i not in subset:continue
        g=games[i-1]
        raw=read(P/'raw'/f'{i:03}.json')
        rp=A/'replays'/f'{i:03}.json.gz'
        assert sha(rp)==raw['old']==digests[rp.name]
        replay=unpack(rp)
        assert g['round']==raw['round']==replay['round']==i and raw['lock']==LOCK
        assert [raw['nodes'],raw['calls']]==job['estimate'][str(i)]
        cnt.update(nodes=raw['nodes'],calls=raw['calls'])
        for name,t in raw['traces'].items():
            k=t['ply']
            try:
                row=examined(t,pick[(i,k)],g,replay,frozen['targets'][str(i)][str(k)])
            except Exception:
                print('check',name,flush=True)
                raise
            cnt.update(positions=1,passes=len(t['passes']),stages=sum(q['count'] for q in t['passes']),state_bytes=t['state']['bytes'])
            rows.append(row)
    return rows,cnt
def describe(w):
    comp=w['iterations'][-1]
    e=comp['alt']
    p=comp['played']
    h=comp['header']
    last=w['iterations'][-4:]
    selected=sum(v['alt']['reduced_only'] for v in last)
    assert len(last)==4 and p['stages'][-1]==2 and e['result']<=h['score']
    label='control' if w['role']=='control' else 'recovered' if w['recovered'] else 'persistent'
    def kind(u):
        q=u['reply_info']
        if u['reply_status']=='wide' and q['beta']==q['alpha']+1:return 'unreduced'
        return u['reply_status']
    return dict(game=w['round'],ply=w['ply'],group=label,pieces=w['pieces'],own=w['own'],score=w['game_score'],gap2k=w['gap'],gap_cp=w['cp'],
           depth=h['depth'],passes=w['calls'],retries=w['calls']-h['depth'],pass_index=comp['pass_index'],
           alpha=h['alpha'],beta=h['beta'],pass_nodes=h['end']-h['start'],total=h['end'],root_moves=comp['legal'],
           played=p['move'],alt=e['move'],triple=w['triple'],quiet=e['quiet'],check=e['check'],tt=e['tt'],
           rank=e['rank'],history=e['history'],order=e['order'],stages='-'.join(map(str,e['stages'])),
           reduced=e['reduced_only'],reduction=e['reduction'] if e['reduced_only'] else 0,requested=e['requested'],
           normal=e['normal'],child_entry=e['entry'],child_main=e['effective'],bound_margin=e['margin'],vs_final=h['score']-e['result'],alt_exit=e['exit'],
           nodes=e['nodes'],node_share=e['nodes']/(h['end']-h['start']),played_nodes=p['nodes'],all_nodes=sum(q['alt']['nodes'] for q in w['iterations']),
           reduced_last4=selected,all_four=selected==4,num_reduced=comp['reduced_only'],rate=comp['reduced_only']/(comp['legal']-1),
           played_reply=p['reply'],played_seen=kind(p),played_best=p['best_reply'],played_reply_nodes=p['reply_nodes'],
           alt_reply=e['reply'],alt_seen=kind(e),alt_best=e['best_reply'],alt_reply_nodes=e['reply_nodes'],alt_tt=e['tt_child'],
           fen=w['fen'])
def summary(xs):
    n=len(xs)
    if not n:return dict(n=0)
    r=[x for x in xs if x['reduced']]
    def split(k,sub=xs):return dict(Counter(str(x[k]) for x in sub))
    def mida(k,sub=xs):return median(x[k] for x in sub) if sub else None
    def covered(pre):
        checked=[x for x in xs if x[pre+'_seen'] in ('wide','unreduced','reduced')]
        return dict(checked=len(checked),became_best=sum(x[pre+'_reply']==x[pre+'_best'] for x in xs),
                    modes=split(pre+'_seen'),nodes=mida(pre+'_reply_nodes'))
    return dict(n=n,reduced_only=len(r),reduced_many=sum(x['pieces']>=21 for x in r),rate=len(r)/n,mean_other_move_rate=mean(x['rate'] for x in xs),
        all_four=sum(x['all_four'] for x in xs),last4=split('reduced_last4'),stages=split('stages'),exit=split('alt_exit'),
        other_than_last4=sum(x['reduced_last4']==0 for x in xs),
        median={k:mida(k) for k in ('root_moves','rank','depth','requested','nodes','node_share','bound_margin','played_nodes')},
        only_reduced=dict(n=len(r),exit=split('alt_exit',r),quiet=sum(x['quiet'] for x in r),median={k:mida(k,r) for k in
              ('rank','depth','reduction','requested','nodes','node_share','bound_margin','played_nodes')}),
        played_reply=covered('played'),alt_reply=covered('alt'))
def tabulate(rows):
    split={}
    for key in ['all','event','persistent','recovered','control']:
        s=[x for x in rows if key=='all' or x['group']==key or (key=='event' and x['group']!='control')]
        split[key]=dict(total=summary(s),many=summary([x for x in s if x['pieces']>=21]),
             middle_high=summary([x for x in s if 21<=x['pieces']<=28]),fewer=summary([x for x in s if x['pieces']<21]))
    events={x['game']:x for x in rows if x['group']!='control'}
    controls={x['game']:x for x in rows if x['group']=='control'}
    games=sorted(set(events)&set(controls))
    assert len(games)==59 and len(events)==64 and len(controls)==60
    pairs={key:dict(Counter(str(int(events[i]['reduced']))+str(int(controls[i]['reduced'])) for i in games if test(i)))
        for key,test in [('all',lambda i:True),('persistent',lambda i:events[i]['group']=='persistent'),
                          ('both_21_plus',lambda i:min(events[i]['pieces'],controls[i]['pieces'])>=21)]}
    persist=split['persistent']['total']
    assert persist['n']==51 and split['recovered']['total']['n']==13
    outcome=persist['reduced_only']>=17 and persist['reduced_many']>=8
    return dict(groups=split,paired=pairs,permit_targeted_test=outcome)
def table(rows):
    buf=io.StringIO()
    wt=csv.DictWriter(buf,list(rows[0]),delimiter='\t',lineterminator='\n')
    wt.writeheader()
    wt.writerows(rows)
    return buf.getvalue().encode()
def main():
    job=check()
    m=read(P/'matched.json')
    assert m['lock']==LOCK
    assert all(sha(P/'raw'/name)==h for name,h in m['files'].items())
    all_rows,c=load(job)
    assert c==m['counts']
    rows=[describe(w) for w in all_rows]
    res=tabulate(rows)
    bind(P/'last-pass.tsv',table(rows))
    bind(P/'iterations.json.gz',gzip.compress(json.dumps(all_rows,separators=(',',':'),sort_keys=True).encode(),compresslevel=6,mtime=0))
    out=dict(res,counts=c,lock=LOCK,digests={f:sha(P/f) for f in ['edges.py','readout.py','matched.json','last-pass.tsv','iterations.json.gz']})
    dump(P/'results.json',out)
    print('Verified',c,sha(P/'results.json'))
    for k in ('persistent','recovered','control'):
        x=out['groups'][k]['total']
        print(k,{v:x[v] for v in ('n','reduced_only','reduced_many','all_four','mean_other_move_rate','stages','exit','played_reply')})
    print('paired',res['paired'],'intervene',out['permit_targeted_test'])
if __name__=='__main__':
    assert __debug__
    main()
