"""Fast CPU-only unit checks. No PyTorch imports, network requests, weight reads or fits."""
import ast, sys, tempfile, json
from pathlib import Path
from unittest.mock import patch
import recipe as r
import numpy as np
import chess
import train

def must_stop(fn,*args):
    try: fn(*args)
    except AssertionError: return
    raise AssertionError('Expected rejection')

def reference_key(fen):
    def mix(x):
        x=((x^(x>>30))*0xbf58476d1ce4e5b9)&((1<<64)-1)
        x=((x^(x>>27))*0x94d049bb133111eb)&((1<<64)-1)
        return x^(x>>31)
    b=chess.Board(fen)
    h=mix(1234567+int(not b.turn))
    for sq,p in b.piece_map().items():
        h^=mix(0x987654321+(p.piece_type-1+6*int(not p.color))*64+sq)
    return mix(h)

def row(fen,cp):
    b=chess.Board(fen)
    pcs=sorted((p.piece_type-1+6*int(not p.color))*64+sq for sq,p in b.piece_map().items())
    return pcs+[768]*(32-len(pcs))+[cp,b.halfmove_clock,b.king(True)|(b.king(False)<<8),int(not b.turn)]

def guards():
    ref=dict(hi=dict(all=dict(n=1536,agree=.82,static_gain=5.,d10_gain=.1),intervals=dict(static_gain=[2.,8.]),
                     white=dict(static_gain=6.),black=dict(static_gain=4.),crowded=dict(static_gain=5.)),
             lo=dict(all=dict(n=1536,static_gain=3.)),gate=dict.fromkeys(range(7),True),passed=True)
    for failure in ('running','primary','product','d10'):
        def fake(p):
            if p.name=='job-status.json': return dict(status='running' if failure=='running' else 'verified')
            if p.name=='result.json':
                x=json.loads(json.dumps(ref))
                if p.parent.name=='quality' and failure=='primary': x['passed']=False
                if p.parent.name=='product':
                    if failure=='product': x['passed']=False
                    if failure=='d10': x['hi']['all']['d10_gain']=0.
                return x
            raise RuntimeError('Guard did not reject before further I/O')
        with patch.object(r,'read',fake), patch.object(r,'completed_schedule',return_value=(failure!='running')):
            for mode in ('check','start','resume'): must_stop(train.main,mode)
    assert 'torch' not in sys.modules

def fixture():
    probes=r.read(r.LABELS/'probes.json')
    sample=[probes[i*96] for i in range(16)]
    pairs=np.array([[row(x[0],x[1]) for x in p['child']] for p in sample],dtype=np.int16)
    keys=np.array([[reference_key(p['fen']),*[reference_key(x[0]) for x in p['child']]] for p in sample],np.uint64)
    r.validate_pairs(pairs,keys)
    for k in (32,33,34,35):
        bad=pairs.copy()
        bad[0,0,k]={32:301,33:2,34:-1,35:3}[k]
        must_stop(r.validate_pairs,bad,keys)
    bad=pairs.copy()
    bad[0]=bad[0,::-1].copy()
    must_stop(r.validate_pairs,bad,keys.copy())
    bad=pairs.copy()
    bad[0,0,0]=bad[0,0,1]
    must_stop(r.validate_pairs,bad,keys)
    bad=keys.copy()
    bad[0,1]^=np.uint64(1)
    must_stop(r.validate_pairs,pairs,bad)
    with tempfile.TemporaryDirectory(dir=r.R) as tmp:
        root=Path(tmp)
        def save(name,x):
            path=root/name
            np.save(path,x)
            return dict(path=name,sha256=r.sha(path),rows=len(x))
        m=dict(schema=1,complete=True,arrays={},exclusions=dict(
            prior=dict(rows=811597824),validation=dict(rows=262144,sha256=r.VAL),
            protected=save('protected.keys.npy',np.array([1],np.uint64))))
        for j,kind in enumerate(('train','holdout')):
            sl=slice(j*8,j*8+8)
            src=np.array([[q['frame'],q['line']] for q in sample[sl]],np.uint32)
            a=save(kind+'.npy',pairs[sl])
            a['source']=save(kind+'.source.npy',src)
            a['keys']=save(kind+'.keys.npy',keys[sl])
            m['arrays'][kind]=a
        with patch.object(r,'SOURCE',root):
            r.atomic(root/'manifest.json',m)
            sets,excluded=r.quiet_data(audit=True)
            assert len(sets['train']['rows'])==8 and len(excluded)==25
            assert r.contains(excluded,keys[8:]).all() and not r.contains(excluded,keys[:8]).any()
            del sets,excluded
            m['exclusions']['protected']=save('protected.keys.npy',np.array([keys[1,2]],np.uint64))
            r.atomic(root/'manifest.json',m)
            must_stop(r.quiet_data,True)
            m['arrays']['train']['sha256']='0'*64
            r.atomic(root/'manifest.json',m)
            must_stop(r.quiet_data,False)

def arithmetic():
    b=chess.Board()
    a=np.array([row(b.fen(),0)]*4,np.int16)
    a[:,33]=[0,1,0,1]
    assert r.material(a).tolist()==[8000]*4
    assert r.deployed(np.array([249,249,-249,-249]),a).tolist()==[266,265,-267,-265]
    target=np.array([100,-30,40,0])
    before=np.array([-1,2,0,1])
    after=np.array([4,-2,1,1])
    rec=r.contrast(target,before,after,np.array([1,1,2,2]))
    assert rec['regret_cp']['parent']==37.5 and rec['regret_cp']['trial']==0
    assert rec['regret_cp']['ci95'][0]>0
    assert [r.steps(i) for i in (1,4095,4096,4097)]==[1,1,1,2]
    assert abs(r.lr(0,415)-.00005)<1e-12 and r.lr(414,415)==.00001

if __name__=='__main__':
    for name in ('recipe.py','rank.py','train.py','verify.py','selftest.py'):
        ast.parse((r.R/name).read_text(encoding='utf8'))
    import values as v
    guards()
    r.check_source_gates()
    pairs=np.array([[100,20],[-30,50],[10,100],[50,-50]],np.int32)
    first=np.array([[0,1],[2,1],[0,0],[2,1]],np.int32)
    assert np.array_equal(v.loss_arrays(pairs,first)['cost'],[80.,80.,45.,0.])
    assert np.array_equal(v.loss_arrays(pairs[:,::-1],first[:,::-1])['cost'],[80.,80.,45.,0.])
    a=v.metrics(np.tile(pairs,(16,1)),np.tile(first,(16,1)),np.tile(pairs,(16,1)),np.repeat(np.arange(16),4))
    assert a['cost']['gain']==51.25 and a['cost']['interval']==[51.25,51.25]
    src,deny=r.data(audit=True)
    rows=src['train']['rows']
    assert len(deny)==5745196 and len(rows)==1901669 and len(src['holdout']['rows'])==123294
    assert int((rows[:,0,32]>rows[:,1,32]).sum())==366063
    assert r.steps(len(rows))==465 and len(rows)%4096==1125
    meta=r.read(v.S/'prepared.json')['holdout']
    x,y,z=[v.arr(meta[name])[:12].copy() for name in ('rows','keys','source')]
    v.validate_pv(x,y,z)
    must_stop(v.validate_pv,x[:,::-1].copy(),y,z)
    x[2,0,33]=7
    must_stop(v.validate_pv,x,y,z)
    assert r.pins()['bootstrap']==20122626
    arithmetic()
    fixture()
    assert 'torch' not in sys.modules
    print('CPU checks passed. Source gates, keys, exclusions, signed pairs, scaling, regret, schedule and syntax. No training.')
