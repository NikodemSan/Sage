from run import *
import numpy as np,chess
from collections import Counter
rr=read('run')
gs=read('grade')
clocks=json.loads((R/'clocks.json').read_bytes())
assert len(rr)==len(samples)==353
assert len(set(r['game'] for r in samples))==144
assert sorted(set(r['pair'] for r in samples))==list(range(1,145))
idx=json.loads((R/"pairs.json").read_bytes())
grades={r['fen']:r for r in gs}
def checkpick(it,soft,hard):
    prev=None
    for r in it:
        if r['nodes']>hard:return dict(reason='hard',**prev)
        if not 'factor' in r:return dict(reason='mate',**r)
        if r['nodes']/r['factor']>soft:return dict(reason='soft',**r)
        prev=r
    raise AssertionError()
seen=set()
rows=[]
for i,(r,s) in enumerate(zip(rr,samples)):
    assert r['i']==s['i']==i
    b=chess.Board(s['fen'])
    assert r['choice']==[checkpick(r['it'],*cap) for cap in r['limits']]
    assert all(t['depth']==j+1 and b.is_legal(chess.Move.from_uci(t['move'])) for j,t in enumerate(r['it']))
    a,f,v=r['choice']
    moves={c['move'] for c in r['choice']}
    def score(c,n):
        if len(moves)==1:return 0
        p=b.copy(stack=False)
        p.push_uci(c['move'])
        seen.add(p.fen())
        cp=-grades[p.fen()][str(n)]['cp']
        return max(-500,min(500,cp))
    for lab,c in [('front',f),('faster',v)]:
        rows.append(dict(i=i,pair=s['pair'],game=s['game'],k=s['k'],cell=s['cell'],arm=lab,weight=s['weight'],base=a['move'],candidate=c['move'],
            original=s['played'],original_match=int(s['played']==a['move']),flip=int(c['move']!=a['move']),baseNodes=a['nodes'],newNodes=c['nodes'],
            depth=c['depth']-a['depth'],hard=int(c['reason']=='hard' or a['reason']=='hard'),d120=score(c,120000)-score(a,120000),d500=score(c,500000)-score(a,500000)))
assert seen==set(grades) and len(gs)==len(seen)
w=np.random.default_rng(171228).multinomial(72,np.ones(72)/72,size=20000)
def stat(a,key,weighted=True):
    ids=[idx[str(x['pair'])] for x in a]
    weights=np.array([x['weight'] if weighted else 1 for x in a])
    den=np.bincount(ids,weights=weights,minlength=72)
    num=np.bincount(ids,weights=weights*np.array([x[key] for x in a]),minlength=72)
    count=w@den
    good=count>0
    return np.round([num.sum()/den.sum(),*np.percentile((w@num)[good]/count[good],[2.5,97.5])],4).tolist()
out={}
for arm in ('front','faster'):
    for cell in ('all',0,1,2):
        a=[x for x in rows if x['arm']==arm and (cell=='all' or x['cell']==cell)]
        ratio=sum(x['newNodes']*x['weight'] for x in a)/sum(x['baseNodes']*x['weight'] for x in a)
        result=dict(n=len(a),weight=sum(x['weight'] for x in a),nodesRatio=round(ratio,4),flip=sum(x['flip'] for x in a),hard=sum(x['hard'] for x in a),
            better=sum(x['d500']>0 for x in a),worse=sum(x['d500']<0 for x in a),maindelta=stat(a,'d500'),sensitivity=stat(a,'d120'),simple=stat(a,'d500',False),
            equal_move=stat(a,'original_match'),depth_gain=stat(a,'depth'))
        out[arm+str(cell)]=result
        print(arm,cell,*[str(result[k]) for k in ('n','nodesRatio','flip','hard','better','worse','maindelta','sensitivity','simple')])
out['clock']={}
for k in (9,19,39,59,-1):
    vals=[(g[k]['oldEnd']/1000,g[k]['newEnd']/1000) for g in clocks if len(g)>k]
    out['clock'][k]=dict(n=len(vals),seconds=np.percentile(vals,[0,10,50,90],axis=0).round(2).tolist())
out['minClock']=min(t['newEnd'] for g in clocks for t in g)/1000
out['gradeFens']=len(gs)
print('base vs played',out['frontall']['equal_move'],out['gradeFens'])
for name,val in [('metrics',out),('rows',rows)]:
    (R/(name+'.json')).write_text(json.dumps(val,indent=1))
(R/'sha256.json').write_text(json.dumps({p.relative_to(R).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in R.rglob('*') if p.suffix in ('.py','.json','.jsonl','.md','.npz') and p.name!='sha256.json'},indent=2))
