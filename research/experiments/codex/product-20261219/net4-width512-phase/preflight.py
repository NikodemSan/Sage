"""Run forward, gradient, export and restore diagnostics only. No optimizer updates."""
from pathlib import Path
import sys, tempfile, subprocess, threading, time, json, importlib.util, math
sys.path.insert(0,str(Path(__file__).resolve().parent/'fast'))
import worker as w
from worker import t, sparse, torch, np, cache
import parity

def main():
    info=t.hardware()
    m=t.read(t.D/'manifest.json')
    blocks=t.read(w.H/'blocks.json')
    for ep in range(4):
        sets=t.groups(m['train'],ep)
        names=[r['file'] for group in sets for r in group]
        assert len(sets)==96 and len(names)==len(set(names))==288 and set(names)==set(blocks)
        assert all(x.startswith(str(i%3)+'-') for i,x in enumerate(names))
    assert 4*len(sets)*w.GROUP==198144 and m['positions']==811597824
    speed=sparse.FastInputs(t)
    base=t.Inputs()
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=16,hidden=512).cuda()
    plain=t.nc.SageNet(kb=16,hidden=512).cuda()
    plain.load_state_dict(net.state_dict())
    validation=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    info['scratch_init_loss']=t.validate(net,speed,validation)
    print('validation at initialization',info)
    x=w.read_group(t.groups(m['train'],0)[0],blocks,threading.Event())
    batchset=torch.from_numpy(x).cuda()
    del x
    perm=w.permutation(0)
    def batch(j):return batchset[perm[j*t.BATCH:(j+1)*t.BATCH]]
    fixture=batch(0).clone()
    a=torch.arange(t.BATCH,device='cuda')
    fixture[:,:32]=torch.where(torch.arange(32,device='cuda')[None,:]<13+(a[:,None]//8192),torch.arange(32,device='cuda')[None,:],768).short()
    fixture[:,34]=((a%64)+256*((a//64)%64)).short()
    fixture[:,35]=(a//4096%2).short()
    f=base.unpack(torch.nn.functional.pad(fixture,(4,0)))
    g=speed.unpack(fixture)
    assert all(torch.equal(q,r) for q,r in zip(f,g))
    assert all(6144<=int(q[:8192,:13].min()) and int(q[:8192,:13].max())<12288 and int(q[8192:,:14].max())<6144 and (q[:,14:]==12288).all() for q in g[:2])
    info['both_banks']=len(fixture)
    del fixture,f,g
    # Smaller chunks avoid a 2 GiB dense reference gather at width 512.
    records=[]
    for qat in (False,True):
        net.qat=plain.qat=qat
        for j in (0,175,515):
            rows=batch(j)
            dense=torch.nn.functional.pad(rows,(4,0))
            f=base.unpack(dense)
            g=speed.unpack(rows)
            assert all(torch.equal(a,b) for a,b in zip(f,g))
            net.zero_grad(set_to_none=True)
            plain.zero_grad(set_to_none=True)
            pred=net(*g[:4])
            ref=torch.cat([plain(*(a[i:i+1024] for a in f[:4])) for i in range(0,t.BATCH,1024)])
            assert torch.isfinite(pred).all() and torch.equal(pred,ref), (j,qat,abs(pred-ref).max().item())
            def loss(p):return t.nc.loss_fn(p,g[4],g[5],torch.zeros_like(g[4]),t.LAM)
            l,r=loss(pred),loss(ref)
            assert torch.equal(l,r)
            l.backward()
            r.backward()
            grad=[float((a.grad-b.grad).norm()/b.grad.norm().clamp_min(1e-18)) for a,b in zip(net.parameters(),plain.parameters())]
            assert max(grad)<5e-6,grad
            records.append(dict(qat=qat,batch=j,loss=l.item(),gradient_relative_error=grad))
            print('matched',j,qat,max(grad))
    info.update(comparisons=records,exact_outputs=len(records)*t.BATCH,steps=0)
    del plain,ref,pred
    torch.cuda.empty_cache()
    net.zero_grad(set_to_none=True)
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    with tempfile.TemporaryDirectory(dir=t.ROOT) as tmp:
        t.RUN=Path(tmp)
        w.save(net,opt,0,'fixture',[])
        restored=t.nc.SageNet(kb=16,hidden=512)
        opt2=torch.optim.Adam(restored.parameters(),lr=.002)
        assert w.restore(restored,opt2,t.RUN/'resume.pt','fixture')==(0,[])
        t.export(net,0,0,[info['scratch_init_loss']],'fixture')
        path=t.RUN/'epoch-0.npz'
        info['parity']=parity.measure(path)
        assert info['parity']['exact']==837
        subprocess.run([sys.executable,'-B','deltas.py',str(path),str(t.RUN/'delta.json')],check=True)
        info['deltas']=t.read(t.RUN/'delta.json')
        assert info['deltas']['compared']['legal']==23859
    t.RUN=t.ROOT/'run'
    info['control_exact']=parity.measure(t.ROOT.parent/'net4-width512/fast/run-4/epoch-4.npz')['exact']
    assert info['control_exact']==837
    info['peak_mib']=torch.cuda.max_memory_allocated()/2**20
    assert not opt.state and not opt2.state
    assert all(torch.equal(a.cpu(),b) for a,b in zip(net.parameters(),restored.parameters()))
    t.atomic(t.ROOT/'preflight.json',info)
    print('Preflight passed. Zero optimizer updates.')
if __name__=='__main__':main()
