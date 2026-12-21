"""Offline game attribution. System Python 3.14.2, NumPy 2.4.3."""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib
import numpy as np
R=Path(__file__).resolve().parent
D=R.parent
SURVEY=D/'net4-product-decisions'
PRODUCT='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def emit(name,obj):
    p=R/name
    x=json.dumps(obj,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if p.exists():
        assert p.read_text(encoding='utf-8')==x,name
    else:
        with p.open('x',encoding='utf-8',newline='\n') as fp:fp.write(x)
def score(result,iswhite):
    q={'1-0':1.,'0-1':0.,'1/2-1/2':.5}[result]
    return q if iswhite else 1.-q
def wdl(seq):
    s=list(seq);c=Counter(s)
    assert set(c)<={0,.5,1}
    return dict(n=len(s),w=c[1],d=c[.5],l=c[0],points=sum(s),net=c[1]-c[0])
def phase(n):
    return '21+' if n>=21 else '16-20' if n>=16 else '9-15' if n>=9 else '<9'
MATCHES={
'512':('net4-product1024-match','0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac','trial'),
'2048':('net4-product2048-match','14ad69b5373a4f8df87cdd0e2ae711dce5ad27859fbf72baa1099e7c348b6524','control'),
'Cross':('net4-product1024-cross-match','c70f537d98273a3d0813e6e9b4966255b2232edcd59dd690b6e9b2bde9222080','control')}
MARKS=(1,5,10,15,20,30,40)
def trajectory(v,t):
    # v is Product's own calls only. Missing scores are never interpreted as equal.
    assert [r['own'] for r in v]==list(range(1,len(v)+1))
    scored=[r for r in v if r['score_cp'] is not None]
    assert scored
    m={}
    for k in MARKS:
        if k>len(v):m[str(k)]=dict(cp=int((t-.5)*600),end=1,carried=0)
        else:
            best=next((w for w in reversed(v[:k]) if w['score_cp'] is not None),None)
            m[str(k)]=dict(cp=max(-300,min(300,best['score_cp'])) if best else 0,end=0,carried=int(not best or best['own']!=k))
    result=dict(marks=m,turns=len(v),scored=len(scored))
    if t==.5:return result
    s=int(t*2-1)
    holds={}
    for th in (75,100,150):
        first=None
        for r in reversed(scored):
            if s*r['score_cp']<th/2:break
            if s*r['score_cp']>=th:first=r
        holds[str(th)]=None if first is None else {k:first[k] for k in ('own','pc','before_ms','score_cp')}
    result['holds']=holds
    return result
def fast(label):
    name,digest,prod=MATCHES[label]
    d=D/name
    idx=d/'postmatch-sha256.json'
    assert digest==sha(idx)
    pins=read(idx)
    def checked(rel):
        p=d/rel
        assert sha(p)==pins[rel]
        return p
    arms=read(checked('spec.json'))['arms']
    assert arms[prod]['network']==PRODUCT
    summary=read(checked('evidence/SUMMARY.json'))
    starts=read(checked('pairs.json'))
    fens={b['fen']:b for b in starts}
    assert len(fens)==len(starts)==300
    rows={}
    for cpu in range(0,12,2):
        moves=[];inits={}
        with checked(f'evidence/cpu{cpu}/match.jsonl').open('rb') as fp:
            for ln in fp:
                x=json.loads(ln);tag=x['event']
                if tag=='setup':
                    assert x['plan_sha256']==summary['plan_sha256']
                    assert x['timing']==dict(increment_ms=100,initial_ms=10000,max_ply=600)
                elif tag=='init':
                    assert x['accepted'] and arms[x['engine']]['network']==x['ready']['network']
                    inits[x['colour']]=x['engine']
                elif tag=='move':
                    assert x['failure'] is None and not x['response']['fallback']
                    assert inits[x['side']]==x['engine']
                    moves.append(x)
                else:
                    assert tag=='game' and x['played']==len(moves)
                    assert x['white']==inits['white'] and x['black']==inits['black']
                    assert x['fen']==moves[0]['request']['fen']
                    side='white' if x['white']==prod else 'black'
                    b=fens[x['fen']]
                    assert b['cp']!=0
                    fav=(b['cp']>0)==(side=='white')
                    t=score(x['result'],side=='white')
                    assert t==(b[side] if prod=='trial' else 1-b['white' if side=='black' else 'black'])
                    assert t==(b['favoured' if fav else 'disadvantaged'] if prod=='trial' else 1-b['disadvantaged' if fav else 'favoured'])
                    calls=[]
                    for j,h in enumerate(moves):
                        assert h['ply']==16+j
                        if h['engine']!=prod:continue
                        v=h['response'];pc=sum(ch.isalpha() for ch in h['request']['fen'].split()[0])
                        calls.append(dict(own=len(calls)+1,pc=pc,score_cp=v['score_cp'],before_ms=h['before_ms']))
                    key=b['common'],fav
                    assert key not in rows
                    rows[key]=dict(opponent=label,opening=b['common'],fen=x['fen'],cp=b['cp'],fav=fav,side=side,
                            score=t,**trajectory(calls,t))
                    moves=[];inits={}
        assert not moves and not inits
    assert len(rows)==600
    actual=wdl(r['score'] if prod=='trial' else 1-r['score'] for r in rows.values())
    assert summary['trial_wdl']==dict(win=actual['w'],draw=actual['d'],loss=actual['l'])
    return [rows[k] for k in sorted(rows)]
def old():
    p=SURVEY/'games.json'
    assert sha(p)=='e61fad8998196cba55513ae35c384c02998bc9b06ef84a1bb2890b6c48e3e59b'
    return read(p)
def slow():
    rows=[]
    for g in old():
        side='white' if g['white']==g['arm'] else 'black'
        t=score(g['result'],side=='white')
        assert t==g['score']
        v=[r for r in g['timeline'] if r['arm']==g['arm']]
        rows.append(dict(opponent='original512',opening=g['opening'],side=side,round=g['round'],score=t,**trajectory(v,t)))
    assert len(rows)==360 and set(Counter(r['opening'] for r in rows).values())=={2}
    return rows
def summarize(rows):
    out=dict(all=wdl(r['score'] for r in rows),calls=sum(r['turns'] for r in rows))
    if 'fav' in rows[0]:
        for b in [False,True]:
            out['fav' if b else 'unfav']=wdl(r['score'] for r in rows if r['fav']==b)
    for k in map(str,MARKS):
        a=[r['marks'][k] for r in rows]
        out['own'+k]=dict(mean=sum(v['cp'] for v in a)/len(a),end=sum(v['end'] for v in a),carried=sum(v['carried'] for v in a))
    for th in ('75','100','150'):
        p=defaultdict(list);o=defaultdict(list)
        for r in rows:
            if r['score']==.5:continue
            v=r['holds'][th]
            p[phase(v['pc']) if v else 'unknown'].append(r['score'])
            o[('1-20' if v['own']<=20 else '21-40' if v['own']<=40 else '41+') if v else 'unknown'].append(r['score'])
        out['first'+th]=dict(pieces={k:wdl(seq) for k,seq in p.items()},own={k:wdl(seq) for k,seq in o.items()})
    return out
def compare(matches):
    profiles={}
    for label,rows in matches.items():
        assert [(x['opening'],x['fav'],x['side'],x['fen'],x['cp']) for x in rows]==[(x['opening'],x['fav'],x['side'],x['fen'],x['cp']) for x in matches['512']]
        assert all(a['opening']==b['opening'] and not a['fav'] and b['fav'] for a,b in zip(rows[::2],rows[1::2]))
        profiles[label]=np.array([[r['score'] for r in rows[::2]],[r['score'] for r in rows[1::2]],
            *[[(a['marks'][k]['cp']+b['marks'][k]['cp'])/2 for a,b in zip(rows[::2],rows[1::2])] for k in map(str,MARKS)]])
    seed=21122601;rng=np.random.default_rng(seed)
    w=rng.multinomial(300,np.full(300,1/300),size=20000).astype(np.float64)/300
    out={}
    for a,b in (('512','2048'),('512','Cross'),('2048','Cross')):
        delta=profiles[a]-profiles[b]
        delta=np.vstack([(delta[0]+delta[1])/2,delta])
        ci=np.quantile(w@delta.T,[.025,.975],axis=0)
        out[a+' minus '+b]={k:dict(diff=float(delta[i].mean()),ci=ci[:,i].tolist()) for i,k in enumerate(['pointsPerGame','unfav','fav']+['cp'+str(k) for k in MARKS])}
    for a,values in profiles.items():
        delta=(values[0]+values[1])/2-.5
        out[a+' direct']=dict(excess=float(delta.mean()),ci=np.quantile(w@delta,[.025,.975]).tolist())
    return out
def main():
    assert __debug__
    f={a:fast(a) for a in MATCHES}
    s=slow()
    report={k:summarize(v) for k,v in dict(**f,recovery=s).items()}
    report['comparisons']=compare(f)
    emit('trajectories.json',dict(**f,recovery=s))
    emit('points.json',report)
    for k in list(f)+['recovery']:
        a=report[k]
        print(k,a['all'],a.get('fav'),a.get('unfav'))
        print('marks',[(round(a['own'+str(i)]['mean'],1),a['own'+str(i)]['end']) for i in MARKS])
        print('sustained 100',a['first100'])
    for k,v in report['comparisons'].items():
        print(k,v.get('pointsPerGame',v))
if __name__=='__main__':main()
