"""Offline descriptive analysis of the archived Product decisions. No engine launch."""
from pathlib import Path
from collections import Counter
from statistics import median
import hashlib,json,sys,platform
R=Path(__file__).resolve().parent
A=R.parent/'net4-product-decisions'
Q=R.parent/'net4-product-opportunity'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def write(p,x):
    data=(json.dumps(x,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if p.exists():assert p.read_bytes()==data,p
    else:
        with p.open('xb') as f:f.write(data)
locks={'decisions.json':'1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e',
       'games.json':'e61fad8998196cba55513ae35c384c02998bc9b06ef84a1bb2890b6c48e3e59b',
       'targets.json':'083e7e7d9560fbe1a3b8db26b9c230f55f487c5c76af376eb18f144e80b98ccb',
       'extended.json':'4f3c9f0edbae80160fe01b3e1d9c301d3115f823b8933abe2e2664f14eca19fb'}
assert __debug__ and all(sha(A/name)==v for name,v in locks.items())
assert sha(Q/'scores.py')=='609ba11d867e6082d1871c05f4b8b651e256cdd32dd0839c4af6ad94e2aea297'
sys.path.insert(0,str(Q))
import scores
from scores import chess
assert Path(scores.__file__).resolve()==Q/'scores.py'
PLIES=[1,2,4,6]
def path(b,pv,net):
    b=b.copy()
    out={}
    orig=b.turn
    for k,u in enumerate(pv,1):
        move=b.parse_uci(u)
        assert b.is_legal(move)
        b.push(move)
        if k not in PLIES or k>=len(pv) or b.occupied.bit_count()<7:continue
        if b.is_game_over() or b.is_repetition(3) or b.is_fifty_moves():continue
        assert b.is_valid() and (orig==b.turn)==(k%2==0)
        reply=b.parse_uci(pv[k])
        quiet=not(b.is_check() or b.is_capture(reply) or reply.promotion or b.gives_check(reply))
        f=b.fen()
        out[str(k)]=dict(fen=f,quiet=quiet,scores={name:val*(1 if b.turn==orig else -1) for name,val in net.both(f).items()})
    return out
def make_row(b,v,role,replay,net):
    d=v['decision']
    original=d['move'];alt=v['alt']
    assert b.fen()==d['fen'] and b.occupied.bit_count()==d['pc']
    assert role=='control' or v['primary']
    parts={}
    for name in ['first','second']:
        rec=v[name]
        assert rec['played']['pv'][0]==original and rec['alt']['pv'][0]==alt
        x=rec['played']['expect2k'];y=rec['alt']['expect2k']
        assert y-x==rec['delta2k'] and 0<=min(x,y)<=max(x,y)<=2000
        low=min(1000,y)-min(1000,x);high=max(1000,y)-max(1000,x)
        assert low+high==y-x
        parts[name]=dict(below=low,above=high,played=x,alt=y)
    assert v['primary']==(v['first']['strong'] and v['second']['strong'])
    rec=v['second']
    branches={k:path(b,rec[k]['pv'],net) for k in ('alt','played')}
    compare={}
    for k in sorted(set(branches['alt'])&set(branches['played'])):
        x=branches['played'][k];y=branches['alt'][k]
        compare[k]={'quiet':x['quiet'] and y['quiet'],**{m:y['scores'][m]-x['scores'][m] for m in ['old','product']}}
    return dict(game=v['round'],ply=d['ply'],role=role,source=v['source'],pc=d['pc'],own=d['own'],
        outcome=v['score'],replay=replay,teacher=parts,played=original,alternative=alt,branches=branches,compare=compare)
def collect(net):
    rows=read(A/'decisions.json')
    assert len(rows)==20648 and sum(v['primary'] for v in rows)==100
    t=read(A/'targets.json');rep=read(A/'extended.json')
    slots={(int(i),j):k for i,x in t.items() for k,j in x.items()}
    assert len(slots)==130
    status={(r['round'],r['ply']):'excluded' for r in rep['excluded']}
    for r in rep['prices']:
        key=(r['round'],r['ply'])
        assert key not in status and slots[key]==r['role']
        status[key]='recovered' if r['recovered'] else 'reversed' if r['reversed'] else 'changed' if r['changed'] else 'same'
    assert status.keys()==slots.keys()
    sample={(v['round'],v['decision']['ply']):v for v in rows if v['primary'] or (v['round'],v['decision']['ply']) in slots}
    assert len(sample)==165
    result=[]
    for g in read(A/'games.json'):
        if str(g['round']) not in t:continue
        b=chess.Board(g['fen'])
        for d in g['timeline']:
            key=(g['round'],b.ply())
            if key in sample:
                v=sample[key]
                assert d['arm']=='trial' and d['move']==v['decision']['move'] and g['score']==v['score']
                result.append(make_row(b,v,slots.get(key,'later'),status.get(key,'not_replayed'),net))
            b.push_uci(d['move'])
    assert len(result)==165 and len({x['game'] for x in result})==65
    assert Counter(r['role'] for r in result)==dict(event=65,later=35,control=65)
    return result
def compare(rows):
    d={}
    for mode in ['matched','matched_quiet','all','quiet']:
        eligible=rows
        if mode.startswith('matched'):
            eligible=[r for r in rows if all(str(i) in r['compare'] and (mode=='matched' or r['compare'][str(i)]['quiet']) for i in [1,2])]
        for i in ([1,2] if mode.startswith('matched') else PLIES):
            k=str(i)
            xs=[x['compare'][k] for x in eligible if k in x['compare'] and ('quiet' not in mode or x['compare'][k]['quiet'])]
            by_model={}
            for m in ['old','product']:
                values=[x[m] for x in xs]
                by_model[m]=dict(favour=sum(z>0 for z in values),tie=values.count(0),against=sum(z<0 for z in values),
                    median_gap=median(values) if values else None)
            d[f'{mode}_{i}']=dict(n=len(xs),**by_model)
        if mode.startswith('matched'):
            sign=lambda x:'+' if x>0 else '-' if x<0 else '0'
            d[mode+'_switches']={m:dict(Counter(sign(r['compare']['1'][m])+sign(r['compare']['2'][m]) for r in eligible)) for m in ['old','product']}
    return d
def describe(xs):
    ans=dict(n=len(xs),games=len({x['game'] for x in xs}),rank=compare(xs))
    for name in ['first','second']:
        costs=[x['teacher'][name] for x in xs]
        low=sum(x['below'] for x in costs);high=sum(x['above'] for x in costs)
        ans[name]=dict(below=low,above=high,below_only=sum(x['alt']<=1000 for x in costs),
            above_only=sum(x['played']>=1000 for x in costs),both=sum(x['played']<1000<x['alt'] for x in costs))
    return ans
def main():
    net=scores.Deployed()
    verify=net.verify()
    rows=collect(net)
    groups={'first':lambda x:True,'unchanged':lambda x:x['replay']=='same','recovered':lambda x:x['replay']=='recovered',
        'many':lambda x:x['pc']>=21,'other':lambda x:x['pc']<21,'late_many':lambda x:x['pc']>=21 and x['own']>20,
        'wins':lambda x:x['outcome']==1,'draws':lambda x:x['outcome']==.5,'losses':lambda x:x['outcome']==0,
        'nonwins':lambda x:x['outcome']!=1,'original':lambda x:x['source']=='original','supplement':lambda x:x['source']=='supplement'}
    pool=[r for r in rows if r['role']=='event']
    gs={k:describe([r for r in pool if fn(r)]) for k,fn in groups.items()}
    gs['all_events']=describe([r for r in rows if r['role']!='control'])
    gs['comparisons']=dict(n=65,rank=compare([r for r in rows if r['role']=='control']))
    assert gs['unchanged']['n']==51 and gs['recovered']['n']==13 and gs['late_many']['n']==19
    write(R/'contrasts.json',rows)
    write(R/'summary.json',dict(groups=gs,inputs=locks,software=[platform.python_version(),chess.__version__,scores.np.__version__],
       scorer=sha(Q/'scores.py'),question=sha(R/'QUESTION.md'),script=sha(Path(__file__)),rows=sha(R/'contrasts.json'),
       models={k:sha(p) for k,p in scores.MODELS.items()},checked=verify))
    for name,x in gs.items():
        z=x['rank']
        def trip(k,m='product'):
            y=z[k][m]
            return '/'.join(str(y[v]) for v in ('favour','tie','against'))
        print(name,x['n'],*(trip(k) for k in ['matched_1','matched_2','matched_quiet_1','matched_quiet_2','quiet_4','quiet_6']),
              'control512',trip('matched_1','old'),trip('matched_2','old'), 'below%:',*(round(100*x[s]['below']/(x[s]['below']+x[s]['above']),1) for s in ['first','second'] if s in x))
if __name__=='__main__':main()
