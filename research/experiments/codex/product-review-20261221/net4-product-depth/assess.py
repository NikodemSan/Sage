"""Recount saved searches, independently match treatment timing and price every change."""
from pathlib import Path
from collections import Counter
import sys,io,csv,json,hashlib,statistics
R=Path(__file__).resolve().parent
P=R.parent/'net4-product-paths'
A=R.parent/'net4-product-decisions'
sys.path.insert(0,str(P))
from edges import read,sha,dump,bind,uci,headers,decode,Edge,np,chess,unpack
def matrix(p):
    with np.load(p,allow_pickle=False) as z:return z['rows']
def inspect(r,g,t,prefix):
    name=r['name']
    i,k=map(int,name.split('-'))
    assert i==g['round'] and r['matched']
    source=read(P/'raw'/f'{i:03}.json')['traces'][name]
    old=r['replay']
    assert source['decision']['observed']==old and r['state']==source['state']['sha']
    assert r['baseline']==source['sha']==sha(P/'raw'/(name+'.npz'))
    assert old['move']==t['played'] and t['values']['played']==r['original']
    assert r['alt']==t['alt']
    b=chess.Board(g['fen'])
    for d in g['timeline']:
        if b.ply()==k:break
        b.push_uci(d['move'])
    assert b.fen()==d['fen'] and d['ply']==k and r['pieces']==b.occupied.bit_count()
    prior=matrix(P/'raw'/(name+'.npz'))
    j,off,h,done=list(headers(source))[-1]
    assert done
    moves,children=decode(h,prior[off:],b,True)
    path=moves[t['alt']]
    reduced=[e.stage for index,e in path]==[0]
    assert reduced==r['eligible']==(prefix['reduced']=='True') and prefix['group']==r['group']
    new=old
    rescue=False
    retries=0
    orig=path[0][1]
    leader=post=None
    if reduced:
        v=r['test']
        assert v['sha']==sha(R/'raw'/(name+'.npz')) and v['activation']==1
        probe=matrix(R/'raw'/(name+'.npz'))
        passes=list(headers(v))
        jj,offset,head,finished=passes[j]
        assert offset==off and source['passes'][:j]==v['passes'][:j]
        assert all(head[key]==h[key] for key in ('depth','alpha','beta','start'))
        assert len(probe)==sum(s['count'] for s in v['passes'])
        for z,a,w,ok in passes[j:]:decode(w,probe[a:a+w['count']],b,ok)
        idx=(path[0][0]-32)//36
        assert v['index']==idx and np.array_equal(probe[:off+idx],prior[:off+idx])
        post=Edge(*probe[off+idx].tolist())
        assert post._asdict()==v['new'] and orig._asdict()==v['old']
        assert orig[:10]==post[:10] and orig[15:18]==post[15:18] and orig[34:]==post[34:]
        assert post.stage==1 and orig.cut==post.cut==1 and orig.newdepth==post.requested==orig.requested+orig.red
        assert sum(bool(m[0]==0 and m[10]==1 and m[1]==orig.m and m[17]==orig.n0) for m in probe[off:])==1
        assert v['decision']['generation']==source['decision']['generation']
        retries=len(passes)-1-jj
        new=v['decision']['observed']
        leader=uci(head['best'])
        rescue=v['decision']['rescue']
        assert new['depth']==old['depth'] and b.parse_uci(new['move'])
    else:assert not ('test' in r or 'grade' in r)
    price=r['original']
    origin='unchanged'
    if reduced and not rescue:
        grade=r['grade']
        price=grade['row']
        u=new['move']
        origin=grade['source']
        if u in (t['alt'],t['played']):
            assert u==t[origin] and price==t['values'][origin]
        else:
            assert origin in ('fresh','previous')
            if origin=='previous':
                f=A/'replays'/f'{i:03}.grades.gz'
                assert read(A/'replay-files.json')[f.name]==sha(f)
                assert grade['trace']==unpack(f)['grades'][str(k)]['trace']
            tr=grade['trace']
            v=tr['trace'][-1]
            assert tr['max_nodes']>=3000000 or v['mate'] is not None or v['depth']==245
            assert v['pv'][0]==u and price['cp']==v['cp'] and price['expect2k']==2*v['wdl'][0]+v['wdl'][1]
        assert price['pv'][0]==u
    clip=lambda a:min(300,max(-300,a))
    cp=clip(price['cp'])-clip(r['original']['cp'])
    ev=price['expect2k']-r['original']['expect2k']
    assert not rescue or 'grade' not in r
    return dict(game=i,ply=k,group=r['group'],pieces=r['pieces'],eligible=reduced,depth=old['depth'],
        original=old['move'],alt=t['alt'],final=new['move'],source='unresolved' if rescue else origin,
        moved=new['move']!=old['move'],nominated=new['move']==t['alt'],rescue=rescue,
        delta2k=ev,cp=cp,gain=ev>=160 and cp>=20,loss=ev<=-160 and cp<=-20,original_nodes=old['nodes'],
        trial_nodes=new['nodes'],extra=new['nodes']-old['nodes'],rank=orig.rank,reduction=orig.red if reduced else 0,
        alpha=orig.alpha,stage0=orig.result,stage1=post.result if reduced else None,
        beat=bool(reduced and post.result>post.alpha),before=orig.n1-orig.n0,after=post.n1-post.n0 if reduced else None,
        exit_before=orig.exit,exit_after=post.exit if reduced else None,first_leader=leader,retries=retries)
def stat(rows):
    def total(k):return sum(r[k] for r in rows)
    n=total('original_nodes')
    return dict(n=len(rows),eligible=total('eligible'),beat=total('beat'),moved=total('moved'),nominated=total('nominated'),
        retries=total('retries'),unresolved=total('rescue'),gains=total('gain'),losses=total('loss'),net=total('gain')-total('loss'),
        cp=total('cp'),expectation=total('delta2k')/2000,original=n,extra=total('extra'),cost=total('extra')/n if n else None,
        higher=sum(r['delta2k']>0 for r in rows),lower=sum(r['delta2k']<0 for r in rows))
def main():
    job=read(R/'lock.json')
    verify=read(R/'verified.json')
    assert sha(R/'lock.json')==verify['lock'] and verify['count']==124
    for folder,key in ((P,'parent'),(R,'scripts'),(R/'probe','engine')):
        assert all(sha(folder/f)==h for f,h in job[key].items())
    assert all(sha(R/'raw'/f)==h for f,h in verify['files'].items())
    assert all(sha(P/'raw'/f)==h for f,h in read(P/'matched.json')['files'].items())
    assert all(sha(A/f)==h for f,h in read(P/'lock.json')['inputs'].items())
    games=read(A/'games.json')
    ts=read(A/'replay-lock.json')['targets']
    with (P/'last-pass.tsv').open(encoding='utf8',newline='') as f:
        table={(int(x['game']),int(x['ply'])):x for x in csv.DictReader(f,delimiter='\t')}
    lines=[]
    for i,k in sorted(table):
        r=read(R/'raw'/f'{i:03}-{k:03}.json')
        assert r['lock']==verify['lock']
        lines.append(inspect(r,games[i-1],ts[str(i)][str(k)],table[i,k]))
    assert len(lines)==124 and Counter(v['group'] for v in lines)==dict(persistent=51,recovered=13,control=60)
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(lines[0]),delimiter='\t',lineterminator='\n')
    writer.writeheader()
    writer.writerows(lines)
    bind(R/'decisions.tsv',buf.getvalue().encode())
    groups={}
    for g in ('all','persistent','recovered','control','event'):
        xs=[s for s in lines if g in ('all',s['group']) or (g=='event' and s['group']!='control')]
        groups[g]=dict(total=stat(xs),many=stat([s for s in xs if s['pieces']>=21]),only=stat([s for s in xs if s['eligible']]))
        print(g,groups[g]['total'])
    p=groups['persistent']
    out=groups['all']['total']
    ev=groups['event']['total']
    gates=dict(valid=out['unresolved']==0,persistent=p['total']['net']>=6,many=p['many']['net']>=3,combined=out['net']>0,
        cost=10*ev['extra']<=ev['original'])
    result=dict(groups=groups,gates=gates,pursue=all(gates.values()),evidence={f:sha(R/f) for f in ('assess.py','decisions.tsv','verified.json')})
    dump(R/'results.json',result)
    print('persistent 21+',p['many'],gates)
if __name__=='__main__':
    assert __debug__
    main()
