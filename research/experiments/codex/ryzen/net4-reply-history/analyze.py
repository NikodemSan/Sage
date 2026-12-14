from profiles import *
from collections import Counter
from statistics import median
policies=['near','first','former']
def evaluate(k,x,extended):
    v=read(W/f'raw/live-{k}.json')['results'];b=v['base'];out={}
    if extended and k in read(W/'budget.json')['arms']:
        v.update(read(W/f'raw/budget-{k}.json')['results'])
    for name,r in v.items():
        if name=='base':continue
        active=not r.get('inactive')
        if not active:r=b
        changedRoot=r['move']!=b['move']
        if changedRoot:
            f=W/f'raw/compare-{k}.json'
            scores=read(f)['scores'] if f.exists() else {}
            if extended and (W/f'raw/more-{k}.json').exists():scores.update(read(W/f'raw/more-{k}.json')['scores'])
            delta=[scores[r['move']][d]['cp']-scores[b['move']][d]['cp'] for d in ['20','22']]
        else:delta=[0,0]
        hits=[j for j in r['used'] if j['searched']]
        promoted=any(j['root']==x['root'] and j['want']==x['reference'] for j in hits)
        out[name]=dict(active=active,hit=bool(hits),correctPromotion=promoted,move=r['move'],change=changedRoot,delta=delta,
            gain=min(delta)>=40,loss=max(delta)<=-40,depth=r['depth']-b['depth'],partial=r['partial'],nodes=r['nodes'],stop=bool(r['stop']),lastComplete=r['calls'][-1]['move'])
    return out
def summarize(live,s,keys):
    out={}
    for name in policies:
        rows=[live[k][name] for k in keys]
        rec={q:sum(x[q] for x in rows) for q in ['active','hit','change','gain','loss','partial','stop']}
        rec.update(n=len(rows),lost=sum(x['depth']<0 for x in rows),depth=sum(x['depth'] for x in rows),
            both=[sum(max(-100,min(100,x['delta'][j])) for x in rows) for j in [0,1]],
            gained=[k for k in keys if live[k][name]['gain']],losses=[k for k in keys if live[k][name]['loss']],
            fullGains=[k for k in keys if live[k][name]['gain'] and not live[k][name]['partial']],
            matched=[k for k in keys if live[k][name]['correctPromotion'] and s[k]['material']])
        out[name]=rec
    return out
def analyze(extended=False):
    s=summary()
    live={k:evaluate(k,x,extended) for k,x in s.items()}
    groups={}
    for tag in ['primary','extra','controls','TWIC','archive','material','all']:
        keys=[k for k,x in s.items() if tag==x['group'] or tag=='archive' and x['group'] in ['primary','extra'] or tag=='material' and x['material'] or tag=='all']
        groups[tag]=summarize(live,s,keys)
    return dict(groups=groups,live=live)
def report(v):
    for group,data in v['groups'].items():
        for n,r in data.items():
            print(group,n,*[r[q] for q in ['n','hit','change','gain','loss','lost','partial','both','gained','losses','matched']])
    for k,x in v['live'].items():
        if any(t['change'] for t in x.values()):print(k,*[(n,r['move'],r['delta'],r['depth'],r['partial']) for n,r in x.items() if r['change']])
if __name__=='__main__':
    v=analyze()
    write(W/'results.json',v);report(v)

