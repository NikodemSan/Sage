from reference import *
def profile(k,c):
    r=read(W/f'raw/trace-{k}.json');v=c['case']
    m=targets(k,c);actual=last(k)
    a=[x for x in r['calls'] if x['accepted']]
    depth=len(a)
    assert depth==r['iterations'][-1]['depth']
    check=W/f'raw/check-{k}.json'
    data=read(check) if check.exists() else {}
    if m and actual and m!=actual:assert 'gap' in data
    if k.startswith('g'):
        group='primary' if int(k[1:])<11 else 'controls' if int(k[1:])<19 else 'extra'
        regret=data['regret'] if group=='controls' else v['gap']
    else:
        group='TWIC'
        regret=[max(s[d]['cp'] for s in c['scores'].values())-c['scores'][v['played']][d]['cp'] for d in ['20','22']]
    prev=[];calls=[];finalists=[];root=[]
    for t in r['calls']:
        for j,y in t['stages'].items():
            rows=[dict(zip(cols,x,strict=True)) for x in t['rows'] if x[0]==int(j)]
            for x in rows:
                if x['move']==m:calls.append(dict(d=t['depth'],accepted=t['accepted'],**x))
        if not t['accepted']:continue
        if t['best']==v['played']:root.append(t['depth'])
        if not t['stages']:continue
        j,y=list(t['stages'].items())[-1]
        if y['reply']==m and m:prev.append(t['depth'])
        if t['best']!=v['played']:continue
        finalists.append(dict(d=t['depth'],reply=y['reply'],score=t['score'],options=[dict(move=x[1],rank=x[2],stage=x[3],diff=-t['score']-x[10],miss=x[8]-x[10]) for x in t['rows'] if x[0]==int(j)]))
    first=lambda v:min((x['d'] for x in v),default=None)
    sig=lambda fn:[x['d'] for x in finalists if 11<=x['d']<depth and x['reply']!=m and any(fn(o) and o['move']==m for o in x['options'])]
    recent=[x for x in finalists if depth-4<=x['d']<depth]
    return dict(k=k,group=group,rootRegret=regret,root=v['played'],depth=depth,rootWins=root,rootFirst=root[0],late=root[0]>=depth-1,
                recentSwitch=len(set(x['best'] for x in a[-5:]))>1,reference=m,actual=actual,gap=data.get('gap'),material=min(data.get('gap',[0]))>=40,
                replyDiff=bool(m and actual and m!=actual),wasBest=prev,asWinner=[x['d'] for x in finalists if x['reply']==m and m],
                recent=[x['reply'] for x in recent],firstSeen=first(calls),firstFull=first(x for x in calls if x['stage']!=0),
                fullNear=sig(lambda o:o['stage']==1 and 0<=o['diff']<=10 and o['miss']>=0),
                reducedNear=sig(lambda o:o['stage']==0 and 0<=o['diff']<=10 and o['miss']>=0),
                lastRank=calls[-1]['rank'] if calls else None,trace=calls)
def summary():
    return {k:profile(k,c) for k,c in {**read(W/'cases.json'),**read(W/'extra-cases.json')}.items()}
if __name__=='__main__':
    s=summary()
    write(W/'profiles.json',s)
    for group in ['primary','extra','controls','TWIC']:
        rows=[x for x in s.values() if x['group']==group]
        print(group,len(rows),'stable,disagree,material,late,switch',*[sum(bool(x[q]) for x in rows) for q in ['reference','replyDiff','material','late','recentSwitch']])
        for x in rows:
            if x['material'] or x['late']:
                print(*(x[k] for k in ['k','rootRegret','gap','depth','rootFirst','firstSeen','firstFull','lastRank','wasBest','asWinner','fullNear','reducedNear']))

