"""Nonzero factor checks in both modes, with no updates on evaluation data."""
from shared import *
import numpy as np
import platform
import tempfile


def compare(net,d,v,qat):
    net.zero_grad(set_to_none=True)
    net.qat=qat
    ref=net.fold(device='cuda')
    regular=net.fold(sparse.model_class(t.nc.SageNet,'fused'),'cuda')
    a=d.unpack(v)
    b=t.Inputs().unpack(torch.nn.functional.pad(v,(4,0)))
    assert all(torch.equal(x,y) for x,y in zip(a,b,strict=True))
    pred=net(*a[:4])
    with torch.no_grad():
        plain=regular(*a[:4])
    assert torch.isfinite(pred).all() and torch.equal(plain,pred)
    target=torch.zeros_like(a[4])
    loss=t.nc.loss_fn(pred,a[4],a[5],target,t.LAM)
    loss.backward()
    dense=[]
    for ix in range(0,len(v),1024):
        r=slice(ix,ix+1024)
        out=ref(*(x[r] for x in b[:4]))
        dense.append(out.detach())
        part=t.nc.loss_fn(out,b[4][r],b[5][r],target[r],t.LAM)
        (part*(len(out)/len(v))).backward()
    logits=torch.cat(dense)
    err=float((logits-pred.detach()).abs().max())
    if qat:
        assert torch.equal(pred,logits),err
    else:
        torch.testing.assert_close(pred,logits,rtol=1e-6,atol=.001)
    grad={k:p.grad for k,p in ref.named_parameters()}
    c=grad['w1'].reshape(8,768,1024).sum(0)
    assert c.norm()>0
    c[320:384]=0
    grad['common']=c
    rel={k:float((p.grad-grad[k]).norm()/grad[k].norm().clamp_min(1e-18)) for k,p in net.named_parameters()}
    assert max(rel.values())<5e-6,rel
    assert net.common.grad[320:384].count_nonzero().item()==0
    return dict(qat=qat,count=len(pred),max_abs_cp=err,folded_fused_exact=True,
                dense_exact=int((pred==logits).sum()),relative_norm_error=rel,loss=float(loss.detach()))


def roundtrip(model,optimizer):
    with tempfile.TemporaryDirectory(dir=ROOT) as wd:
        t.RUN=Path(wd)
        key='preflight-only'
        w.save(model,optimizer,1,key,[])
        other=Shared().cuda()
        opt=torch.optim.Adam(other.parameters(),lr=.002)
        assert w.restore(other,opt,t.RUN/'resume.pt',key)==(1,[])
        assert set(model.state_dict())==set(other.state_dict())
        for k,v in model.state_dict().items():
            assert torch.equal(v,other.state_dict()[k])
        a,b=optimizer.state_dict(),opt.state_dict()
        assert a['param_groups']==b['param_groups'] and len(a['state'])==len(b['state'])==5
        for i,st in a['state'].items():
            for k,x in st.items():
                assert torch.equal(x.cpu(),b['state'][i][k].cpu())
        # Compare independent quantization of (residual + broadcast factor) with exported weights.
        path=t.RUN/'check.npz'
        bound=t.nc.export_npz(other.fold(),path)
        with np.load(path,allow_pickle=False) as z:
            x=model.w1.detach().cpu().numpy().reshape(8,768,1024)
            y=model.common.detach().cpu().numpy().copy()
            y[320:384]=0
            expected=np.rint((x+y).astype(np.float64)*t.nc.QA).astype(np.int16)
            assert np.array_equal(z['w1'][:-1],expected.reshape(6144,-1))
            assert np.array_equal(z['b1'],z['w1'][-1]) and bound<32767
        return dict(model_exact=True,adam_exact=True,weights_exact=True,acc_bound=int(bound))


def main():
    assert not (ROOT/'checks.json').exists()
    env=t.hardware()
    inputs=check()
    env.update(python=platform.python_version(),numpy=np.__version__)
    manifest=t.read(t.D/'manifest.json')
    d=sparse.FastInputs(t)
    net=Shared().cuda()
    val=torch.from_numpy(t.read_block(manifest['validation'])[:,4:].copy()).cuda()
    assert net.common.count_nonzero().item()==0 and len(val)==262144
    initial=t.validate(net,d,val)
    assert initial==INITIAL
    # Use a genuine training batch for gradients and a single discarded optimizer step.
    first=t.groups(manifest['train'],0)[0][0]
    cached=t.read(P/'fast/blocks.json')[first['file']]
    assert cached['source']==first['sha256']
    v=torch.from_numpy(w.cache.read(cached)[:t.BATCH].copy()).cuda()
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    observed=w.apply_step(net,opt,d,v,0,198144)
    assert net.common.count_nonzero()>0 and net.common[320:384].count_nonzero()==0
    a=[compare(net,d,v,qat) for qat in [False,True]]
    ckpt=roundtrip(net,opt)
    with torch.no_grad():
        net.w1[0,0]=4.
        net.w1[-1,12]=-4.
        desired=net.effective().clamp(-3.,3.)
        net.clip()
        err=float((desired-net.effective()).abs().max())
        assert err<1.e-6
    s=dict(checks_passed=True,inputs=inputs,environment=env,parent=PARENT,initial=initial,
           original_batch=first,first_loss=float(observed),comparisons=a,roundtrip=ckpt,
           max_abs_clip_error=err,peak_allocated=torch.cuda.max_memory_allocated())
    print(s)
    w.atomic(ROOT/'checks.json',s)


if __name__=='__main__':
    main()
