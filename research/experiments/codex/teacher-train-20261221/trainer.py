"""Fused Product trainer and dense parity checks. Import no search code."""
from config import *
import math
import numpy as np
import platform
import tempfile

check_inputs()
sys.path.insert(0,str(VALUE))
try:
    import rank as q
finally:
    os.chdir(R)
assert Path(q.__file__)==VALUE/'rank.py'
assert Path(q.r.__file__)==VALUE/'recipe.py'
t=q.t
torch=q.torch
PARENT=198144
assert q.r.STEPS==PARENT and q.r.BASE==WEIGHTS and q.r.ADAM==ADAM
assert q.r.GROUP==GROUP and t.BATCH==REPLAY*2 and t.SCALE==SCALE['original'] and t.LAM==.95


def runtime():
    try:
        env=q.runtime()
    finally:
        os.chdir(R)
    torch.manual_seed(SEED)
    return {**env,'python':platform.python_version(),'numpy':np.__version__}


def lr(step):
    assert 0<=step<STEPS
    return .00002+.00004*(1+math.cos(math.pi*step/(STEPS-1)))


def losses(net,d,batch,keep,arm):
    f=d.unpack(batch)
    pred=net(*f[:4])
    fresh=batch[:REPLAY,32].float()*SCALE[arm]
    y=torch.cat([fresh,f[4][REPLAY:]])
    # Use the same float32 complement as nnue_common.loss_fn.
    lam=torch.full_like(y,t.LAM)
    target=lam*torch.sigmoid(y/400)+(1-lam)*(f[5]+1)*.5
    err=(torch.sigmoid(pred/400)-target).square()
    a=err[:REPLAY].mean()
    b=(err[REPLAY:]*keep).mean()
    return torch.stack([.5*(a+b),a,b])


def export(net,path,arm,step,lock):
    tmp=path.with_suffix('.partial.npz')
    info=dict(parent=WEIGHTS,adam=ADAM,parent_steps=PARENT,steps=step,arm=arm,seed=SEED,lock=lock,
              replay_factor=t.SCALE,score_factor=SCALE[arm],score_share=t.LAM,replay_slots=REPLAY,
              dataset='official-stockfish/master-binpacks',qat=True)
    bound=int(t.nc.export_npz(net,tmp,info))
    z=dict(np.load(tmp,allow_pickle=False))
    w=z['w1'].astype(np.int64)
    assert z['w1'].dtype==np.int16 and w.shape==(6145,1024)
    assert np.array_equal(w[-1],z['b1']) and z['w2'].shape==(8200,)
    assert int(np.max(abs(w[-1])+32*np.max(abs(w[:-1]),axis=0)))<32767 and bound<32767
    meta=json.loads(str(z['metadata']))
    assert meta['contract']['name']=='sage-k8-product1024'
    meta.update(trained_from_scratch=False,lineage_trained_from_scratch=True,
                labels='Stockfish self-play replay and '+arm+' archive continuation')
    z['metadata']=np.array(json.dumps(meta,sort_keys=True))
    np.savez(tmp,**z)
    tmp.replace(path)
    return dict(sha256=sha(path),acc_bound=bound)


def fixture(arm):
    raw=[]
    for frame in (arm+'-00','original-01'):
        base=AREA/frame
        p=base/'accepted.bin'
        x=read(base/'acquired.json')
        assert x['accepted.bin']==next(y['accepted.bin'] for y in read(R/'acquired.json')
                                       if y['spec']['id']==frame)
        a=np.fromfile(checked(p,x['accepted.bin']),dtype='<i2',count=40*REPLAY).reshape(-1,40)
        raw.append(a[:,4:])
    return torch.from_numpy(np.concatenate(raw).copy(order='C')).cuda()


def dense(net,d,arm):
    batch=fixture(arm)
    keep=torch.arange(REPLAY,device='cuda')%257!=0
    ref=t.nc.SageNet(kb=8,hidden=1024).cuda()
    ref.load_state_dict(net.state_dict())
    ref.qat=True
    net.zero_grad(set_to_none=True)
    f=t.Inputs().unpack(torch.nn.functional.pad(batch,(4,0)))
    g=d.unpack(batch)
    assert all(torch.equal(a,b) for a,b in zip(f,g,strict=True))
    with torch.no_grad():
        fast=net(*g[:4])
    logits=torch.cat([ref(*(v[i:i+1024] for v in f[:4])) for i in range(0,t.BATCH,1024)])
    assert torch.equal(fast,logits) and torch.isfinite(logits).all()
    zero=torch.zeros_like(f[4])
    a=t.nc.loss_fn(logits[:REPLAY],batch[:REPLAY,32].float()*SCALE[arm],
                   f[5][:REPLAY],zero[:REPLAY],t.LAM)
    b=t.nc.loss_fn(logits[REPLAY:][keep],f[4][REPLAY:][keep],
                   f[5][REPLAY:][keep],zero[REPLAY:][keep],t.LAM)*keep.float().mean()
    goal=.5*(a+b)
    observed=losses(net,d,batch,keep,arm)
    torch.testing.assert_close(observed,torch.stack([goal,a,b]),rtol=1e-6,atol=1e-9)
    observed[0].backward()
    goal.backward()
    grad=[float((p.grad-v.grad).norm()/v.grad.norm().clamp_min(1e-18))
          for p,v in zip(net.parameters(),ref.parameters(),strict=True)]
    assert all(g<5e-6 for g in grad),grad
    net.zero_grad(set_to_none=True)
    return dict(exact_outputs=t.BATCH,masked=int((~keep).sum()),observed=observed.tolist(),
                dense_loss=float(goal.detach()),gradient_relative_error=grad)


def preflight():
    env=runtime()
    fast=q.sparse.FastInputs(t)
    start,opt,_=q.model()
    assert start.qat
    observed=t.validate(start,fast,q.validation())
    assert abs(observed-read(RUN/'verified.json')['history'][-1])<1e-9
    probes={arm:dense(start,fast,arm) for arm in ARMS}
    with tempfile.TemporaryDirectory(dir=AREA) as sub:
        path=Path(sub)/'zero.npz'
        z=export(start,path,'original',0,'preflight')
        q.same_weights(RUN/'epoch-4.npz',path)
        save=Path(sub)/'zero.pt'
        torch.save(dict(model=start.state_dict(),optimizer=opt.state_dict(),step=0,lock='zero'),save)
        restored,optim,state=q.model(save)
        assert state['lock']=='zero'
        assert all(torch.equal(a,b) for a,b in zip(start.parameters(),restored.parameters(),strict=True))
        for k,b in opt.state_dict()['state'].items():
            assert all(torch.equal(v,optim.state_dict()['state'][k][u]) for u,v in b.items())
    report=dict(environment=env,parent=WEIGHTS,adam=ADAM,parent_updates=PARENT,validation=observed,
                scales=SCALE,exact_zero=True,optimizer_roundtrip=True,bound=z['acc_bound'],
                tests=probes,first=lr(0),last=lr(STEPS-1),
                code={n:sha(R/n) for n in ('trainer.py','config.py','sources.py','prepare.py','PLAN.md')})
    put(R/'preflight.json',report)
    print('clean preflight',env,'initial loss',observed,'max grad diff',
          max(max(x['gradient_relative_error']) for x in probes.values()))


if __name__=='__main__':
    preflight()
