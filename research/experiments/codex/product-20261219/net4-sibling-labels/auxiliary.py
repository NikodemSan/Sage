"""Evaluate another pinned model without rerunning any teacher searches."""
from prefix import R,read,save,sha,Path
from quality import OUT
import os,ctypes,subprocess,time,json,sys
for k in list(os.environ):
    if k.startswith('SAGE_'):del os.environ[k]
os.environ.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
def inputs(tag):
    assert tag=='product'
    src=R.parent/'net4-product1024-match'
    e=src/'engines'/'trial'
    meta=src/'postmatch-sha256.json'
    assert sha(meta.read_bytes())=='0e28b32e9b0eca7004a963019e887a6a04ce83dd208d61538e31b81cc02754ac'
    pins=read(src/'pins.json')['trial']
    assert sha((src/'pins.json').read_bytes())==read(meta)['pins.json']
    for k,h in pins.items():assert sha((e/k).read_bytes())==h
    return e,1024,pins
def lock(tag):
    return dict(code=sha(Path(__file__).read_bytes()),net=inputs(tag)[2],python=sys.version,
                plan=sha((R/'RELEVANCE.md').read_bytes()),rows=sha((R/'probes.json').read_bytes()),
                prior=sha((OUT/'result.json').read_bytes()),checks=sha((OUT/'ok.json').read_bytes()))
def lane(tag,k):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(k*2))
    dest=R/tag
    z,width,pins=inputs(tag)
    sys.path.insert(0,str(z))
    import numpy as np,numba,chess,zengine,zboard as zb,zeval as ze,zsearch
    assert Path(zsearch.__file__).resolve()==z/'zsearch.py'
    def call(fen):
        a=zengine.Engine(str(z/'weights.npz'))
        assert a.w1.shape==(6145,width) and a.tt.nbytes==128*1024**2
        bd,st,_,_=zb.new_state()
        zb.set_fen(bd,st,fen)
        st[zb.ST_PLY]=0
        acc=np.zeros_like(a.acc)
        ze.nn_refresh(bd,acc,0,a.w1,a.b1)
        ev=int(ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,0,a.w1,a.w2,a.b2))
        ret=a.search(fen,1000000,1000000,max_depth=10,allow_rescue=False)
        assert not a.last_info['stats']['stop'] and chess.Board(fen).parse_uci(ret[0]) and ret[2]<=10
        return dict(stm=ev,ret=ret,stats=a.last_info['stats'])
    rows=[]
    for sample in read(R/'probes.json')[k::6]:
        rows.append(dict(i=sample['i'],fen=sample['fen'],children=[call(c[0]) for c in sample['child']]))
    assert len(rows)==256
    save(dest/f'lane-{k}.json',dict(k=k,cpu=2*k,rows=rows,numpy=np.__version__,numba=numba.__version__,
        chess=chess.__version__,params=zsearch.PARAMS,net=pins['weights.npz']))
def check(tag):
    from grade import load,aggregate
    import chess,numpy as np
    arr=load()
    original=read(OUT/'result.json')
    assert original['hi']==aggregate(arr,8)
    samples=read(R/'probes.json')
    dest=R/tag
    hashes={}
    other=arr.copy()
    for k in range(6):
        path=dest/f'lane-{k}.json'
        b=read(path)
        env=read(OUT/f'env-{k}.json')
        assert all(b[key]==env[key] for key in ('k','cpu','numpy','numba','chess','params'))
        assert b['net']==read(dest/'lock.json')['net']['weights.npz']
        hashes[path.name]=sha(path.read_bytes())
        for row,sample in zip(b['rows'],samples[k::6],strict=True):
            i=sample['i']
            assert row['i']==i and row['fen']==sample['fen'] and arr[i,0]==i
            for r,c in zip(row['children'],sample['child'],strict=True):
                assert chess.Board(c[0]).parse_uci(r['ret'][0]) and r['stats']['stop']==0 and r['stats']['nodes']>0
            left,right=row['children']
            other[i,5]=right['stm']-left['stm']
            other[i,6]=right['ret'][1]-left['ret'][1]
    low=aggregate(other,7)
    hi=aggregate(other,8)
    gate=dict(teacher=hi['all']['agree']>=.7,advantage=hi['all']['static_gain']>=4,
              uncertainty=hi['intervals']['static_gain'][0]>1,colors=min(hi[x]['static_gain'] for x in ('white','black'))>0,
              shallow=low['all']['static_gain']>0,crowded=hi['crowded']['static_gain']>0,search=hi['all']['d10_gain']>0)
    assert original['hi']['all']['agree']==hi['all']['agree']
    assert lock(tag)==read(dest/'lock.json')
    save(dest/'result.json',dict(files=hashes,lo=low,hi=hi,gate=gate,passed=all(gate.values()),both=all(gate.values()) and original['passed']))
    print(hi['all'],hi['intervals']['static_gain'],hi['intervals']['d10_gain'],gate)
def main(tag):
    m=lock(tag)
    dest=R/tag
    if dest.exists():assert m==read(dest/'lock.json') and not (dest/'result.json').exists()
    else:dest.mkdir();save(dest/'lock.json',m)
    start=time.monotonic()
    with (dest/'workers.log').open('a') as log:
        jobs=[subprocess.Popen([sys.executable,'-B','-u',__file__,tag,str(k)],creationflags=subprocess.CREATE_NO_WINDOW,
                   stdout=log,stderr=log) for k in range(6) if not (dest/f'lane-{k}.json').exists()]
        codes=[p.wait() for p in jobs]
    print(codes,round(time.monotonic()-start,3))
    assert not any(codes)
    check(tag)
if __name__=='__main__':
    if len(sys.argv)==2:main(sys.argv[1])
    else:lane(sys.argv[1],int(sys.argv[2]))
