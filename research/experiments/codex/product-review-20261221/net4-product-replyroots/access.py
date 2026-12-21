"""Can the saved search itself supply the diagnostic challenger?"""
from pathlib import Path
import sys,csv,json
from collections import Counter
import numpy as np
from measure import R,D,A,P,read,sha,emit
sys.path.insert(0,str(P))
import edges
def rank(name):
    i,k=map(int,name.split('-'))
    z=read(P/'raw'/f'{i:03}.json')['traces'][name]
    f=P/'raw'/(name+'.npz')
    assert sha(f)==z['sha']
    with np.load(f,allow_pickle=False) as mat:m=mat['rows']
    o=z['decision']['observed']
    winner=o['move'];dep=o['depth'];tot=Counter();ranks={}
    seq=z['decision']['sequence']
    full=[s['move'] for s in seq if s['move']!=winner]
    recent=[s['move'] for s in seq[-4:] if s['move']!=winner]
    for index,offset,h,done in edges.headers(z):
        if h['depth']<=dep-4:continue
        raw=m[offset:offset+h['count']]
        items=[edges.Edge(*v.tolist()) for v in raw[(raw[:,0]==0)&(raw[:,10]>=0)]]
        assert items and sum(v.n1-v.n0 for v in items)<=h['end']-h['start']
        for e in items:
            u=edges.uci(e.m)
            if u!=winner:tot[u]+=e.n1-e.n0
            if h['depth']==dep and done:ranks[u]=e.rank
    assert offset+h['count']==len(m)
    order=sorted(tot,key=lambda u:(-tot[u],u))
    assert order
    return dict(winner=winner,work=dict(tot),order=order,ranks=ranks,leaders=full,recent=recent,choice=recent[-1] if recent else order[0])
def stats(a):
    x=[r for r in a if r['available']]
    return dict(n=len(a),available=len(x),availableCrowded=sum(r['pc']>=21 for r in x),
        top3=sum(r['top3'] for r in a),ever=sum(r['ever'] for r in a),
        second=sum(r['rank']==2 for r in a),selected=[r['key'] for r in x])
def main():
    rows=read(R/'comparisons.json')
    out={};cache={}
    targets=read(A/'replay-lock.json')['targets']
    traces={(int(r['game']),int(r['ply'])):r for r in csv.DictReader((P/'last-pass.tsv').read_text().splitlines(),delimiter='\t')}
    for x in rows:
        name=x['key'];i,k=map(int,name.split('-'))
        r=traces[i,k];v=targets[str(i)][str(k)]
        if name not in cache:cache[name]=rank(name)
        z=cache[name]
        m=x['challenger']
        assert z['winner']==x['original']==v['played'] and m==v['alt']
        assert z['ranks'][m]==int(r['rank']) and r['group']==x['group']
        x.update(available=z['choice']==m,ever=m in z['leaders'],top3=m in z['order'][:3],rank=z['ranks'][m])
        raw=read(R/'raw'/(name+'.json'))
        p=x['n'] if x['budget']=='long' else x['n']//20
        last={}
        for role in ('played','alt'):
            a=raw['arms'][role]
            last[role]=next((q for q in reversed(a['seq']) if q['nodes']<=p),None)
        select=all(last.values()) and last['played']['score_cp']>last['alt']['score_cp']
        assert select==x['switch']
        gap=v['values']['alt']['expect2k']-v['values']['played']['expect2k']
        assert x['wdl2k']==(gap if select else 0)
    for b in ('short','long'):
        for g in ('persistent','recovered','control'):
            a=[x for x in rows if x['budget']==b and x['group']==g]
            v=out[b+'_'+g]=dict(all=stats(a),switched=stats([x for x in a if x['switch']]),
                 strong=stats([x for x in a if x['switch'] and x['margin']>=20]))
            print(b,g,v['switched'])
    s=out['short_persistent']['switched']
    out['permit']=s['available']>=3 and s['availableCrowded']>=2
    emit('selectors.json',cache);emit('access.json',out)
    print('permit',out['permit'])
if __name__=='__main__':
    assert __debug__;main()
