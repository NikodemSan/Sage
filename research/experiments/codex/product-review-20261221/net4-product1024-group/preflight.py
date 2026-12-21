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
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=8,hidden=1024).cuda()
    plain=t.nc.SageNet(kb=8,hidden=1024).cuda()
    validation=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    info['scratch_init_loss']=t.validate(net,speed,validation)
    print('validation at initialization',info)
    gen=torch.Generator(device='cpu').manual_seed(t.SEED)
    assert torch.equal(net.w1.cpu(),torch.randn((6144,1024),generator=gen)*0.03)
    expect=torch.randn((8,1024),generator=gen)*0.02*(256/512)**0.5
    assert torch.equal(net.w2[:,:1024].cpu(),expect)
    assert torch.equal(net.w2[:,1024:2048].cpu(),torch.randn((8,1024),generator=gen)*0.125)
    assert torch.all(net.w2[:,2048:2064]==0.25)
    assert not torch.count_nonzero(net.w2[:,2064:]).item()
    assert not net.b1.count_nonzero().item() and not net.b2.count_nonzero().item()
    info['reference_init_loss']=0.007077254820615053
    assert abs(info['scratch_init_loss']-info['reference_init_loss'])<1e-8
    # Exercise positive and saturated group units and both views in the fixture.
    with torch.no_grad():
        net.w2[:,2064:].copy_(torch.randn((8,16),generator=gen)*0.09)
        net.w2[:,2048]=-0.5
        net.w2[:,2049]=1.5
    info['fixture']='nonzero output coefficients and two saturation paths, preflight only'
    plain.load_state_dict(net.state_dict())
    x=w.read_group(t.groups(m['train'],0)[0],blocks,threading.Event())
    batchset=torch.from_numpy(x).cuda()
    del x
    perm=w.permutation(0)
    def batch(j):return batchset[perm[j*t.BATCH:(j+1)*t.BATCH]]
    # Smaller chunks avoid a 4 GiB dense reference gather at width 1024.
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
            sections=[]
            for a,b in [(0,1024),(1024,2048),(2048,2064),(2064,2080)]:
                f1=net.w2.grad[:,a:b]
                f2=plain.w2.grad[:,a:b]
                assert (f1.abs().sum(1)>0).all()
                sections.append(float((f1-f2).norm()/f2.norm().clamp_min(1e-18)))
            grad.extend(sections)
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
        restored=t.nc.SageNet(kb=8,hidden=1024)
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
    timings=[]
    for trial in range(2):
        for width,model,d in [(1024,net,speed)]:
            for qat in (False,True):
                model.qat=qat
                def run(i):
                    model.zero_grad(set_to_none=True)
                    result=d.loss(model,batch(i))
                    result.backward()
                    return result
                for j in range(8):run(j)
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                tick=time.perf_counter()
                for j in range(96):value=run(j+8)
                torch.cuda.synchronize()
                ms=1000*(time.perf_counter()-tick)/96
                assert math.isfinite(value.item())
                timings.append(dict(width=width,qat=qat,ms=ms,peak_mib=torch.cuda.max_memory_allocated()/2**20))
                print(timings[-1])
    assert not opt.state and not opt2.state
    assert all(torch.equal(a.cpu(),b) for a,b in zip(net.parameters(),restored.parameters()))
    info['timings']=timings
    t.atomic(t.ROOT/'preflight.json',info)
    print('Preflight passed. Zero optimizer updates.')
if __name__=='__main__':main()
