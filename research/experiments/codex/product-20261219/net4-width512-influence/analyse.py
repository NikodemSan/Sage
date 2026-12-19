from work import *
import chess, numpy as np
verify()
rr,sf,grade=map(read,('run','sf','grade'))
gs={a['fen']:a for a in grade}
def after(root,m):
    b=chess.Board(root['fen'])
    b.push_uci(m)
    return b.fen()
def price(f,n):
    g=gs[f][str(n)]
    return -g['cp']
rows=[]
for r in rr:
    i=r['i']
    root=roots[i]
    a=r['ref']
    assert a['stats']['nodes']==163840 or abs(a['ret'][1])>=20000
    for ev in r['events']:
        n=len(rows)
        lb=sf[n]
        assert lb['i']==n and lb['fen']==ev['fen']
        node,key,stand,beta,ply,raw,new=ev['arg']
        assert new+stand==2*beta-1 and (stand>=beta)==ev['cut'] and (new>=beta)!=ev['cut']
        assert len(ev['path'])==ply
        b=chess.Board(root['fen'])
        for u in ev['path']:b.push_uci(u)
        assert b.fen()==ev['fen']
        d=ev['after']
        assert d['stats']['nodes']==163840 or abs(d['ret'][1])>=20000
        a0,a1=a['ret'][0],d['ret'][0]
        f0,f1=after(root,a0),after(root,a1)
        sides=[(lb[str(t)]['cp']-beta+0.5)*(1 if ev['cut'] else -1) for t in [30000,120000]]
        label='error' if max(sides)<=-15 else 'control' if min(sides)>=15 else 'mixed'
        x=dict(n=n,i=i,node=node,ply=ply,stand=stand,new=new,beta=beta,raw=raw,cut=ev['cut'],gap=abs(new-stand),label=label,
               group=ev['group'],carry=ev['carry'],m=a0,m2=a1,change=int(a0!=a1),score=int(a['ret'][1]!=d['ret'][1]),
               trajectory=int(a['it']!=d['it']),d120=price(f1,120000)-price(f0,120000),d500=price(f1,500000)-price(f0,500000),
               s30=lb['30000']['cp'],s120=lb['120000']['cp'],stop=[a['partial'],d['partial']] if 'partial' in a else [])
        rows.append(x)
assert len(rows)==len(sf)
assert set(gs)=={after(roots[x['i']],x[k]) for x in rows for k in ['m','m2']}
w=np.random.default_rng(171227).multinomial(72,np.ones(72)/72,size=20000)
def stat(arr,key):
    den=np.bincount([x['i'] for x in arr],minlength=72)
    num=np.bincount([x['i'] for x in arr],weights=[x[key] for x in arr],minlength=72)
    count=w@den
    good=count>0
    return np.round([num.sum()/den.sum(),*np.percentile((w@num)[good]/count[good],[2.5,97.5])],4).tolist()
def summary(a):
    if not a:return {'n':0}
    return dict(n=len(a),games=len(set(x['i'] for x in a)),flip=sum(x['change'] for x in a),
                changedGames=len(set(x['i'] for x in a if x['change'])),changedScore=sum(x['score'] for x in a),
                changedIt=sum(x['trajectory'] for x in a),better=sum(x['d500']>0 for x in a),worse=sum(x['d500']<0 for x in a),
                d500=stat(a,'d500'),d120=stat(a,'d120'),change=stat(a,'change'),gap=stat(a,'gap'),carry=stat(a,'carry'))
out={'all':summary(rows)}
for lab in ['error','control','mixed']:
    a=[x for x in rows if x['label']==lab]
    out[lab]=summary(a)
    for name in ['carried','random']:
        out[lab+name]=summary([x for x in a if x['group']==name])
    for cut in [False,True]:
        out[lab+str(cut)]=summary([x for x in a if x['cut']==cut])
pairs=[]
for i in range(72):
    for g in ['carried','random']:
        for cut in [True,False]:
            a=[x for x in rows if x['i']==i and x['group']==g and x['cut']==cut]
            opts=sorted((abs(x['gap']-y['gap']),abs(x['carry']-y['carry']),abs(x['node']-y['node']),x['n'],y['n']) for x in a if x['label']=='error' for y in a if y['label']=='control')
            used=set()
            for *_,u,v in opts:
                if u in used or v in used:continue
                used.update([u,v])
                pairs.append(dict(i=i,error=u,control=v,**{key:rows[u][key]-rows[v][key] for key in ['d500','d120','change','gap','carry']}))
for k in ['error','control']:
    out['matched'+k]=summary([rows[p[k]] for p in pairs])
out['matchedDiff']={key:stat(pairs,key) for key in ['d500','d120','change','gap','carry']}
out['capped']=sum(a['after']['stats']['nodes']==163840 for r in rr for a in r['events'])
out['baseCapped']=sum(r['ref']['stats']['nodes']==163840 for r in rr)
out['grade_fens']=len(grade)
for k in ['all','error','control','mixed','matchederror','matchedcontrol','matchedDiff','capped','baseCapped','grade_fens']:print(k,out[k])
for name,obj in [('rows',rows),('pairs',pairs),('metrics',out)]:
    (R/(name+'.json')).write_text(json.dumps(obj,indent=1))
(R/'sha256.json').write_text(json.dumps({p.relative_to(R).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in R.rglob('*') if p.suffix in ('.py','.json','.jsonl','.md','.npz') and p.name!='sha256.json'},indent=2))
