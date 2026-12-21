"""Check the final integer export against the actual last optimizer step. Python 3.12."""
from shared import *
import math
import numpy as np


def main():
    env=t.hardware()
    s=t.read(OUT/'status.json')
    pre=t.read(ROOT/'checks.json')
    assert pre['inputs']==check() and pre['checks_passed']
    key='product-shared-'+t.sha(ROOT/'checks.json')
    assert s['lock']==key and s['state']=='complete'
    assert s['total']==s['step']==198144 and s['qat'] and s['lr']==.00002
    assert len(s['history'])==4 and all(math.isfinite(x) and x>0 for x in s['history'])
    exports={}
    for ep,loss in enumerate(s['history'],1):
        row=t.read(OUT/f'fold-{ep}.json')
        name=f'epoch-{ep}.npz'
        assert row['steps']==49536*ep and row['sha256']==t.sha(OUT/name)
        assert row['qat']==(ep==4) and row['lock']==key and row['loss']==loss
        assert row['common_rms']>0
        with np.load(OUT/name,allow_pickle=False) as z:
            meta=t.json.loads(str(z['metadata']))
            assert meta['contract']['name']=='sage-k8-product1024' and meta['trained_from_scratch']
            tc=meta['training']
            assert tc==dict(epoch=ep,steps=49536*ep,recipe=key,loss=loss,lam=t.LAM,
                score_factor=t.SCALE,seed=t.SEED,batch=t.BATCH,initialization='random',
                dataset='official-stockfish/master-binpacks')
            assert z['w1'].dtype==z['w2'].dtype==np.int16
            assert z['w1'].shape==(6145,1024) and z['w2'].shape==(8200,)
            assert np.array_equal(z['b1'],z['w1'][-1]) and z['b2']==0
            a=z['w1'].astype(np.int64)
            bound=int((np.abs(a[-1])+32*np.max(np.abs(a[:-1]),axis=0)).max())
            assert bound<32767
            exports[name]=dict(**row,abs_bound=bound)
    ckpt=OUT/'resume.pt'
    net=Shared()
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    assert w.restore(net,opt,ckpt,key)==(s['total'],s['history'])
    assert len(opt.state)==5
    assert all(int(v['step'])==198144 and torch.isfinite(v['exp_avg']).all()
               and torch.isfinite(v['exp_avg_sq']).all() for v in opt.state.values())
    assert net.common[320:384].count_nonzero()==0
    def arr(x):
        with torch.no_grad():
            return x.detach().cpu().numpy()
    # Reconstruct independently on CPU from the learned component and residual.
    raw=arr(net.w1).reshape(8,768,1024)+arr(net.common)
    u=np.rint(raw.astype(np.float64)*t.nc.QA).astype(np.int16).reshape(6144,1024)
    v=np.column_stack((arr(net.w2),arr(net.b2)))
    with np.load(OUT/'epoch-4.npz',allow_pickle=False) as z:
        assert np.array_equal(z['w1'][:-1],u)
        assert np.array_equal(z['b1'],np.rint(t.nc.QA*arr(net.b1).astype(np.float64)))
        assert np.array_equal(z['w2'],np.rint(t.nc.QB*v.astype(np.float64)).ravel())
    manifest=t.read(t.D/'manifest.json')
    valid=torch.from_numpy(t.read_block(manifest['validation'])[:,4:].copy()).cuda()
    net.cuda()
    net.qat=True
    folded=net.fold(sparse.model_class(t.nc.SageNet,'fused'),'cuda')
    loss=t.validate(folded,sparse.FastInputs(t),valid)
    assert loss==s['history'][-1] and len(valid)==262144
    assert s['engine_check']['exact']==837 and s['engine_check']['sha256']==exports['epoch-4.npz']['sha256']
    info=dict(steps=s['step'],lock=key,history=s['history'],optimizer=t.sha(ckpt),status=t.sha(OUT/'status.json'),
              checks=t.sha(ROOT/'checks.json'),exports=exports,code=t.sha(ROOT/'verify_fit.py'),environment=env,
              validation=dict(reference=LAST,shared=loss,relative=loss/LAST-1,passes=loss<=LAST*1.03),
              folded_reload=True)
    path=ROOT/'completed.json'
    if path.exists():
        assert t.read(path)==info
    else:
        w.atomic(path,info)
    print(info['validation'],exports['epoch-4.npz']['sha256'])


if __name__=='__main__':
    main()
