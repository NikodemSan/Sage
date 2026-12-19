"""Verify final exported eval, attach held-out labels and recount frontier ordering."""
from pathlib import Path
import sys,os,json,hashlib
R=Path(__file__).resolve().parent
W=R.parent
D=R.parents[1]
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',SAGE_NUMBA_CACHE='0')
import numpy as np,chess
sys.path.insert(0,str(W))
import zboard as zb,zeval as ze
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(l) for l in p.read_text().splitlines()]
def values(z,fens):
    w1=z['w1']
    w2=np.ascontiguousarray(z['w2'],np.float64)
    b2=np.int32(z['b2'])
    bd,st,_,_=zb.new_state()
    acc=np.zeros((zb.MAX_PLY+2,2,528),np.int32)
    vals=[]
    for f in fens:
        zb.set_fen(bd,st,f)
        st[zb.ST_PLY]=0
        ze.nn_refresh(bd,acc,0,w1,z['b1'])
        assert np.all(acc[0,:,513]//8==int(w1.shape[0]==12289 and chess.popcount(chess.Board(f).occupied)<14))
        vals.append(ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,0,w1,w2,b2))
    return np.asarray(vals)
def calc():
    d=W/'fast/run-4'
    assert read(W/'pipeline.json')['state']=='complete'
    audit=read(d/'verified.json')
    assert audit['steps']==198144 and sha(d/'epoch-4.npz')==audit['exports']['epoch-4.npz']==read(d/'deltas.json')['weights']
    assert sha(W/'fast/ready.json')+'-epochs-4'==audit['lock']=='3624fb9d8077220c8122aa792c91f3c032459bcfc942092e57dca01ae721194f-epochs-4'
    paths=[D/'net4-width512/fast/run-4/epoch-4.npz',d/'epoch-4.npz']
    assert sha(paths[0])=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    for f,h in read(R/'reference/info.json')['files'].items():assert sha(R/f)==h
    a,b=[dict(np.load(p,allow_pickle=False)) for p in paths]
    game=read(W/'test.json')
    for net,k in [(a,'h512_812m'),(b,'h512_phase')]:
        assert values(net,[r['fen'] for r in game]).tolist()==audit['scores'][k]['per_row']
    roots={r['key']:r for k in [6,10] for r in rows(R/f'reference/{k}.jsonl')}
    refs=[roots[str(i)+'-0'] for i in range(720)]
    fs=[r['fen'] for r in refs]
    assert fs==[c['picks'][0]['fen'] for c in read(R/'sample.json')['cases']]
    meta=dict(weights=[sha(p) for p in paths],history=audit['history'],control=read(paths[0].with_name('verified.json'))['history'],
        old_games=audit['scores']['h512_phase']['delta']['h512_812m'],root={},pairs={})
    u,v=values(a,fs),values(b,fs)
    y=np.array([r['trace'][-1]['cp'] for r in refs])
    n=np.array([chess.popcount(chess.Board(f).occupied) for f in fs])
    rng=np.random.default_rng(17122615)
    def ci(control,cand,ids):
        z=cand-control
        _,ix=np.unique(ids,return_inverse=True)
        g=max(ix)+1
        w=rng.multinomial(g,np.ones(g)/g,size=10000)
        dist=w@np.bincount(ix,weights=z)/(w@np.bincount(ix))
        return dict(n=len(z),B=float(control.mean()),C=float(cand.mean()),delta=float(z.mean()),interval=np.quantile(dist,[.025,.975]).tolist())
    valid=(abs(y)<=300)&np.array([not chess.Board(f).is_check() for f in fs])
    for lo,hi in [(7,32),(7,13),(14,32),(12,15),(22,32)]:
        m=valid&(n>=lo)&(n<=hi)
        meta['root'][f'{lo}-{hi}']=ci(abs(u[m]-y[m]),abs(v[m]-y[m]),np.where(m)[0])
    F=D/'net4-width512-frontier'
    fc=read(F/'trace.json')
    c=[c for r in fc for p in r['pairs'] for c in p['children']]
    ids=np.array([r['i'] for r in fc for p in r['pairs']])
    f=[r['fen'] for r in c]
    x,t=values(a,f),values(b,f)
    assert x.tolist()==[r['raw'] for r in c]
    data=dict(root_control=u,root_phase=v,root_sf=y,counts=n,inband=valid,front_control=x,front_phase=t)
    for cap in [30000,120000]:
        l=sorted([r for p in F.glob(f'sf{cap}-*.jsonl') for r in rows(p)],key=lambda a:a['i'])[48:]
        assert [r['fen'] for r in l]==f
        sf=np.array([r['cp'] for r in l])
        data['front_sf'+str(cap)]=sf
        m=(abs(sf.reshape(-1,2))<=300).all(1)
        gap=lambda z:(z[::2]-z[1::2])[m]
        dy=gap(sf)
        regret=lambda z:abs(dy)*(1-np.sign(gap(z)*dy))*.5
        meta['pairs'][str(cap)]=dict(regret=ci(regret(x),regret(t),ids[m]),gap=ci(abs(dy-gap(x)),abs(dy-gap(t)),ids[m]))
    meta['code']=sha(R/'inspect_phase.py')
    np.savez(R/'static_scores.npz',**data)
    (R/'static.json').write_text(json.dumps(meta,indent=1))
    print(json.dumps(meta))
if __name__=='__main__':calc()

