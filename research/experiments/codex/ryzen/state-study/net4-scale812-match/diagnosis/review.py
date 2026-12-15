from deep import *
from statistics import median
def leads():
    data=json.load(open('leads.json'))
    for t in ('70','100','150'):
        for w in (True,False):
            a=[r for r in data if r['win']==w and r['lead'][t]]
            v=[r['lead'][t] for r in a]
            print(t,'win' if w else 'draw',len(v),len(set(r['id'] for r in a)),sum(r['leader']=='scale812' for r in a),[sum(lo<=m<=hi for p,m in v) for lo,hi in [(21,32),(9,20),(0,8)]],median([p//2+1 for p,m in v]) if v else None)
    print('Round, winner, ply/pieces for 70,100,150')
    for r in data:
        if r['win']:print(r['id'],r['leader'],*r['lead'].values())
def review():
    q=results('deep')
    cs=json.load(open('short.json'))
    assert len(cs)==len(q)
    for c in cs:
        c['gap2'],c['s2']=diff(c,q[c['id'],c['p']])
        c['stable']=any(s-c['s1'][c['played']]>=70 and c['s2'][u]-c['s2'][c['played']]>=70 for u,s in c['s1'].items())
        print(c['id'],c['p'],'L' if c['lost'] else 'D',c['arm'],c['men'],c['played'],c['logged']['score_cp'],round(c['clock']/1000),round(c['n']/1e6,2),c['gap'],c['gap2'],c['s2'],'*' if c['stable'] else '')
    json.dump(cs,open('review.json','x'),indent=1)
if __name__=='__main__':leads();review()
