"""Check both schedules and cached CUDA features against the pinned recipe before training."""
from pathlib import Path
import sys, os
os.environ['SAGE_SCALE_EPOCHS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent/'fast'))
import worker as w
from worker import t, sparse, torch, np, cache
info=t.hardware()
lock=w.check_lock()
m=t.read(t.D/'manifest.json')
blocks=t.read(w.H/'blocks.json')
for count in (1,4):
    sets=[g for ep in range(count) for g in t.groups(m['train'],ep)]
    assert len(sets)==96*count and len(sets)*w.GROUP==49536*count
    for i in range(count):
        names=[r['file'] for group in sets[96*i:96*i+96] for r in group]
        assert len(names)==len(set(names))==288 and set(names)==set(blocks)
        assert all(name.startswith(str(j%3)+'-') for j,name in enumerate(names))
net=sparse.model_class(t.nc.SageNet,'fused')().cuda()
fast=sparse.FastInputs(t)
v=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
initial=t.validate(net,fast,v)
assert initial==t.read('check.json')['scratch_init_loss']
for name in ['0-01.bin','1-01.bin','2-01.bin']:
    a=cache.read(blocks[name])[:t.BATCH].copy()
    x=torch.from_numpy(a).cuda()
    f,s,b,k,sc,r=fast.unpack(x)
    kings=np.stack((a[:,34]&255,a[:,34]>>8),1)
    refs=t.sl_spec.features(a[:,:32],a[:,35]&255,kings,'sage')
    for actual,ref in zip((f,s,b,k),refs):assert np.array_equal(actual.cpu().numpy(),ref)
    assert np.array_equal(r.cpu().numpy(),a[:,35]>>8)
    assert np.allclose(sc.cpu().numpy(),a[:,32]*t.SCALE,atol=.0001)
    for qat in (False,True):
        net.qat=qat
        with torch.no_grad():assert torch.isfinite(fast.loss(net,x))
info.update(scratch_init_loss=initial,features=3*t.BATCH,steps=[49536,198144],lock=lock)
t.atomic(t.ROOT/'preflight.json',info);print(info)
