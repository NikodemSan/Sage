"""Product 1024 continuation. Reuse the original fused trainer without writing to it."""
import math, os, sys, json
from pathlib import Path
import recipe as r
import numpy as np
for key in list(os.environ):
    if key.startswith('SAGE_'): del os.environ[key]
os.environ['SAGE_NUMBA_CACHE']='0'
sys.dont_write_bytecode=True
sys.path[:0]=[str(r.T20/'fast'),str(r.T20)]
try:
    import worker as old
    from worker import torch, sparse, cache, t
finally:
    os.chdir(r.R)
assert old.H==r.T20/'fast' and t.ROOT==r.T20
assert Path(sparse.__file__)==r.T20/'fast/sparse.py' and Path(cache.__file__)==r.T20/'fast/cache.py'
assert Path(t.nc.__file__)==r.T20/'nnue_common.py'
assert t.BATCH==r.BATCH and t.LAM==.95 and t.SCALE==.32
assert t.nc.QA==255 and t.nc.QB==4096 and t.nc.CP_SCALE==400

def runtime():
    try:
        os.chdir(r.T20)
        env=t.hardware()
        assert old.check_lock()==r.READY+'-epochs-4'
    finally:
        os.chdir(r.R)
    torch.manual_seed(r.SEED)
    assert torch.cuda.get_device_capability()==(7,5)
    return env

def model(saved=None):
    path=r.OLD/'resume.pt' if saved is None else saved
    ck=torch.load(path,weights_only=True,map_location='cpu')
    if saved is None:
        assert ck['lock']==r.READY+'-epochs-4' and ck['step']==r.STEPS
        assert (ck['epoch'],ck['index'])==(4,0)
        assert ck['history']==r.read(r.OLD/'verified.json')['history']
        course=0
    else: course=ck['step']
    assert len(ck['optimizer']['state'])==4
    assert all(int(v['step'])==r.STEPS+course for v in ck['optimizer']['state'].values())
    assert all(torch.isfinite(x).all() for x in ck['model'].values())
    for state in ck['optimizer']['state'].values():
        assert torch.isfinite(state['exp_avg']).all() and torch.isfinite(state['exp_avg_sq']).all()
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=8,hidden=1024).cuda()
    net.qat=True
    net.load_state_dict(ck['model'])
    opt=torch.optim.Adam(net.parameters())
    opt.load_state_dict(ck['optimizer'])
    assert len(opt.param_groups)==1
    return net,opt,{k:v for k,v in ck.items() if k not in ('model','optimizer')}

def replay_groups():
    manifest=r.read(t.D/'manifest.json')
    assert manifest['positions']==811597824 and manifest['validation']['sha256']==r.VAL
    return t.groups(manifest['train'],4)

def validation():
    m=r.read(t.D/'manifest.json')
    arr=t.read_block(m['validation'])
    assert len(arr)==262144
    return torch.from_numpy(arr[:,4:].copy()).cuda()

def replay(group,excluded):
    # Verify the three original cached streams before using any row.
    inputs=r.read(r.T20/'fast/blocks.json')
    groups=replay_groups()
    count=r.GROUP*r.REPLAY
    rows=torch.empty((count,36),dtype=torch.int16,device='cuda')
    valid=np.ones(count,dtype=np.bool_)
    begin=0
    for rec in groups[group]:
        entry=inputs[rec['file']]
        assert rec['sha256']==entry['source']
        block=cache.read(entry)
        assert len(block)==rec['count']==count//3
        end=begin+len(block)
        for j in range(0,len(block),65536):
            sub=block[j:j+65536]
            keys=r.board_keys(sub)
            valid[begin+j:begin+j+len(sub)]=~r.contains(excluded,keys)
        # Decompressed bytes are immutable. The copy is local and released each stream.
        rows[begin:end].copy_(torch.from_numpy(block.copy()))
        begin=end
        del block
    assert begin==count and valid.mean()>.99
    gen=torch.Generator(device='cuda').manual_seed(r.SEED+group)
    order=torch.randperm(count,device='cuda',generator=gen).reshape(r.GROUP,r.REPLAY)
    return rows,torch.from_numpy(valid).cuda(),order

def chunk(rows,start,stop):
    # Preserve the last partial batch. Padded pairs contribute no loss or statistics.
    arr=np.array(rows[start*r.PAIRS:stop*r.PAIRS],copy=True,order='C')
    assert len(arr)>0 and r.steps(len(arr))==stop-start
    required=(stop-start)*r.PAIRS
    x=torch.empty((required,2,36),dtype=torch.int16,device='cuda')
    x[:len(arr)].copy_(torch.from_numpy(arr))
    if len(arr)<required:
        x[len(arr):]=x[0].clone()
    return x.view(-1,r.REPLAY,36)

def batch(x,replay_set,index):
    rows,mask,order=replay_set
    ids=order[index]
    return torch.cat((x,rows[ids])),mask[ids]

class Mixed:
    def __init__(self):
        self.fast=sparse.FastInputs(t)
        self.mat=torch.tensor(r.MATERIAL,dtype=torch.int32,device='cuda')

    def loss(self,pred,packed,keep,n):
        assert 0<n<=r.PAIRS and pred.shape==(r.BATCH,) and keep.shape==(r.REPLAY,)
        # Replay keeps T20's unpacked scores, results and lambda. Do not apply
        # the binpack conversion factor to the archive centipawn comparisons.
        anchor=pred[r.REPLAY:]
        scores=packed[r.REPLAY:,32].float()*t.SCALE
        outcomes=(packed[r.REPLAY:,35]>>8).float()
        target=t.LAM*torch.sigmoid(scores/400.)+(1-t.LAM)*(outcomes+1)*.5
        absolute=((torch.sigmoid(anchor/400.)-target).square()*keep).sum()/r.REPLAY
        x=packed[:2*n]
        mat=self.mat[x[:,:32].long()>>6].sum(1)
        # Continuous surrogate for the material and clock floors. Assess the
        # exported model separately with integer engine arithmetic.
        factor=(208+mat//120).float()/256*(1-x[:,33].float()/212)
        y=pred[:2*n]*factor
        delta=y[1::2]-y[0::2]
        gap=x[1::2,32].float()-x[0::2,32].float()
        relative=(torch.sigmoid(delta/r.TEMPERATURE)-torch.sigmoid(gap/r.TEMPERATURE)).square().sum()/r.PAIRS
        # One error per anchor and one per pair, divided by 16,384 inputs.
        return torch.stack((.5*absolute+.25*relative,absolute,relative))

    def evaluate(self,net,x,mask,n):
        u=self.fast.unpack(x)
        pred=net(*u[:4])
        return self.loss(pred,x,mask,n)

def dense_parity(net,mixed,x,keep,n):
    # Independent dense unpack, forward, label conversion, material and objective.
    dense=t.nc.SageNet(kb=8,hidden=1024).cuda()
    dense.load_state_dict(net.state_dict())
    dense.qat=True
    net.zero_grad(set_to_none=True)
    f=t.Inputs().unpack(torch.nn.functional.pad(x,(4,0)))
    g=mixed.fast.unpack(x)
    assert all(torch.equal(a,b) for a,b in zip(f,g))
    pred=net(*g[:4])
    ref=torch.cat([dense(*(a[i:i+1024] for a in f[:4])) for i in range(0,r.BATCH,1024)])
    assert torch.equal(pred,ref) and torch.isfinite(pred).all()
    score=mixed.loss(pred,x,keep,n)
    at=slice(r.REPLAY,None)
    orig=t.nc.loss_fn(ref[at][keep],f[4][at][keep],f[5][at][keep],torch.zeros_like(f[4][at][keep]),t.LAM)
    orig=orig*keep.float().mean()
    data=x[:2*n].cpu().numpy()
    phase=(208+r.material(data)//120).astype(np.float32)/256.
    scale=phase*(1.-data[:,33].astype(np.float32)/212.)
    q=(ref[:2*n]*torch.from_numpy(scale).cuda()).reshape(n,2)
    observed=q[:,1]-q[:,0]
    expected=torch.from_numpy(np.diff(data[:,32].reshape(n,2),axis=1).ravel()).cuda().float()
    comp=torch.nn.functional.mse_loss(torch.sigmoid(observed/400.),torch.sigmoid(expected/400.),
                                      reduction='sum')/r.PAIRS
    goal=.5*orig+.25*comp
    torch.testing.assert_close(score,torch.stack((goal,orig,comp)),rtol=1e-6,atol=1e-9)
    score[0].backward()
    goal.backward()
    grad=[float((p.grad-v.grad).norm()/v.grad.norm().clamp_min(1e-18))
          for p,v in zip(net.parameters(),dense.parameters())]
    assert all(math.isfinite(g) and g<5e-6 for g in grad),grad
    net.zero_grad(set_to_none=True)
    return dict(exact_outputs=r.BATCH,valid_pairs=n,valid_replay=int(keep.sum()),
                components=score.tolist(),reference=float(goal.detach()),gradient_relative_error=grad)

def export(net,path,step,key):
    tmp=path.with_suffix('.partial.npz')
    info=dict(initialization='warm start, own Product1024 T20 + Adam',parent=r.BASE,
              parent_steps=r.STEPS,steps=step,recipe=key,seed=r.SEED,qat=True,
              replay_score_factor=t.SCALE,lambda_replay=t.LAM,sibling_score_factor=1,
              sources=['official-stockfish/master-binpacks','Lichess eval database 2026-12-02'])
    bound=t.nc.export_npz(net,tmp,info)
    assert bound<32767
    with np.load(tmp,allow_pickle=False) as z:
        data=dict(z)
    w=data['w1'].astype(np.int64)
    assert w.shape==(6145,1024) and data['w2'].shape==(8200,)
    assert np.array_equal(w[-1],data['b1']) and int(np.max(abs(w[-1])+32*np.max(abs(w[:-1]),axis=0)))<32767
    meta=json.loads(str(data['metadata']))
    assert meta['contract']['name']=='sage-k8-product1024'
    meta.update(trained_from_scratch=False,lineage_trained_from_scratch=True,
                labels='Stockfish engine games and relative Lichess MultiPV child scores')
    data['metadata']=np.array(json.dumps(meta,sort_keys=True))
    np.savez(tmp,**data)
    tmp.replace(path)
    return dict(weights=r.sha(path),accumulator_bound=bound)

def same_weights(a,b):
    with np.load(a,allow_pickle=False) as before,np.load(b,allow_pickle=False) as after:
        assert set(before.files)==set(after.files)
        for k in before.files:
            if k=='metadata':
                assert json.loads(str(before[k]))['contract']==json.loads(str(after[k]))['contract']
            else:
                assert before[k].dtype==after[k].dtype and np.array_equal(before[k],after[k]),k
