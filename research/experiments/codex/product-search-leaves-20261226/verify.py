"""Recount from GitHub evidence only, using parent-relative values and legal replay."""
from pathlib import Path
import gzip, hashlib, json, math, collections, tarfile, sys
import chess

R=Path(__file__).resolve().parent
L=Path(sys.argv[1]) if len(sys.argv)>1 else R.parent/'product-20261219/net4-sibling-labels'
def read(p):return json.loads(p.read_bytes())
def records(n):
    with gzip.open(R/(n+'.jsonl.gz')) as stream:return [json.loads(s) for s in stream]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(b,q):
    for name,nodes in (('lo',120000),('hi',500000)):
        z=b.copy(stack=False)
        v=q[name]
        assert v['nodes']>=nodes or v['mate'] is not None
        for m in v['pv']:z.push_uci(m)

def verify():
    assert __debug__
    report=read(R/'results.json')
    pin=read(R/'inputs.json')
    for k,h in (report['files']|pin['code']).items():assert sha(R/k)==h,k
    assert sha(L/'probes.json')==pin['probes']
    assert sha(L/'quality.tar.gz')=='c10f7a4c8cfffeb0a851acaa800f1d284300eec86e40a58ddd92dc3c1e42bbe1'
    probes=read(L/'probes.json')
    with tarfile.open(L/'quality.tar.gz') as ar:
        data={m.name.split('/')[-1]:ar.extractfile(m).read() for m in ar if m.isfile() and m.name.endswith('.json')}
    assert hashlib.sha256(data['ok.json']).hexdigest()==pin['quality']
    hashes=json.loads(data['ok.json'])
    grades={}
    for k in range(6):
        for g in records('grade-'+str(k)):
            key=g['i'],g['j']
            assert key not in grades
            grades[key]=g
    old,new=records('original'),records('observed')
    assert len(old)==len(new)==3072
    rows=records('comparisons')
    used=[]
    totals=collections.defaultdict(list)
    plies=collections.Counter()
    for i,q in enumerate(probes):
        key=f'{i:04d}.json'
        assert hashlib.sha256(data[key]).hexdigest()==hashes[key]
        src=json.loads(data[key])
        assert src['input']==q
        pair=[]
        for j,(fen,y,m,_) in enumerate(q['child']):
            v=new[i*2+j].copy()
            leaf=v.pop('leaf',None)
            assert v==old[i*2+j] and (v['i'],v['j'])==(i,j)
            b=chess.Board(q['fen'])
            mover=b.turn
            b.push_uci(m)
            assert b.turn!=mover and b.fen()==v['fen']==fen
            check(b,src['result'][j])
            if not leaf:continue
            assert leaf['path'][0]==v['ret'][0]
            for u in leaf['path']:b.push_uci(u)
            sign=1 if b.turn==mover else -1
            assert b.fen()==leaf['fen'] and sign*leaf['corrected']==-v['ret'][1]
            if len(b.piece_map())<7 or b.is_game_over():continue
            pair.append((j,b,sign,v,leaf,y))
        if len(pair)<2:continue
        used.append(i)
        vals=collections.defaultdict(list)
        for j,b,sign,v,leaf,y in pair:
            g=grades.pop((i,j))
            assert g['fen']==b.fen()
            check(b,g)
            plies[str(len(leaf['path']))]+=1
            for k,a in dict(x=-v['ret'][1],y=-y,s=-v['static'],r=sign*leaf['raw'],
                t_lo=sign*g['lo']['cp'],t_hi=sign*g['hi']['cp'],
                c_lo=-src['result'][j]['lo']['cp'],c_hi=-src['result'][j]['hi']['cp']).items():
                vals[k].append(a)
                assert rows[2*len(used)-2+j][k]==-a
        for ref in ('lo','hi'):
            dx=[(u-v)/4 for u,v in zip(vals['y'],vals['x'])]
            ds=[(u-v)/4 for u,v in zip(vals['y'],vals['s'])]
            rec={}
            for name,k,t,d in [('leaf','r','t_',dx),('child','x','c_',dx),('direct','s','c_',ds)]:
                l,h=vals[t+ref]
                def losses(p):
                    a,b=p
                    regret=max(l,h)-(l if a>b else h if b>a else (l+h)*.5)
                    if a==b:regret=min(regret,150.)
                    return dict(gap=min(abs((l-h)-(a-b)),300.),
                        individual=(min(abs(l-a),300)+min(abs(h-b),300))*.5,cost=min(regret,300.))
                base=losses(vals[k])
                end=losses([a+b for a,b in zip(vals[k],d)])
                for m in base:
                    rec[name+'_'+m]=base[m]
                    rec[name+'_'+m+'_gain']=base[m]-end[m]
                if k=='r':
                    rec['beat_shrink']=losses([a-b/4 for a,b in zip(vals[k],vals['x'])])['gap']-end['gap']
                    rec['beat_transfer']=losses([a+b for a,b in zip(vals[k],ds)])['gap']-end['gap']
            for panel in ('all','crowded' if 21<=q['pieces']<=28 else 'other',
                          'two_plies' if all(len(z[4]['path'])==2 for z in pair) else 'longer'):
                totals[ref+'_'+panel].append(rec)
    assert not grades and used==read(R/'eligible.json')['indices']
    assert len(used)==report['n'] and plies==report['path_lengths']
    nmetrics=0
    for p,recs in totals.items():
        target=report['panels'][p]
        assert len(recs)==target['pairs']
        for k in recs[0]:
            mu=math.fsum(d[k] for d in recs)/len(recs)
            assert abs(mu-target['metrics'][k][0])<.00000051,(p,k,mu)
            nmetrics+=1
    print('Recount OK',len(used),'pairs,',nmetrics,'parent-relative means,',len(old),'matching searches')
if __name__=='__main__':verify()
