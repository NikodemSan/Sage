"""No updates. Check the exact starting point, then force a nonzero readout for diagnostics."""
from pathlib import Path
import sys, tempfile, subprocess, threading, time, json, math, hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent/'fast'))
import worker as w
from worker import t,sparse,torch,np
import parity
from adapt import B,BASE,FAST,NETWORK,sha,read

def main():
    assert __debug__ and not w.R.exists() and not (t.ROOT/'preflight.json').exists()
    assert sha(B/'ready.json')==BASE and sha(B/'fast/ready.json')==FAST
    assert sha(B/'fast/run-4/epoch-4.npz')==NETWORK
    assert sha(B/'preflight.json')==read(B/'ready.json')['files']['preflight.json']
    info=t.hardware()
    assert torch.__version__=='2.9.1+cu126' and sys.version_info[:2]==(3,12)
    assert torch.cuda.get_device_capability()==(7,5)
    m=t.read(t.D/'manifest.json')
    blocks=t.read(w.H/'blocks.json')
    assert t.read('cache-check.json')['shards']==288
    orders=[]
    for ep in range(4):
        sets=t.groups(m['train'],ep)
        names=[r['file'] for group in sets for r in group]
        assert len(sets)==96 and len(names)==len(set(names))==288 and set(names)==set(blocks)
        assert all(x.startswith(str(i%3)+'-') for i,x in enumerate(names))
        orders.append(hashlib.sha256('\n'.join(names).encode()).hexdigest())
    info.update(orders=orders,seed=t.SEED,python=sys.version.split()[0],numpy=np.__version__)
    assert 4*len(sets)*w.GROUP==198144 and m['positions']==811597824
    speed=sparse.FastInputs(t)
    base=t.Inputs()
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=8,hidden=1024).cuda()
    assert torch.count_nonzero(net.final)==0
    validation=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    info['scratch_init_loss']=t.validate(net,speed,validation)
    print('validation at initialization',info['scratch_init_loss'],flush=True)
    assert info['scratch_init_loss']==read(B/'preflight.json')['scratch_init_loss']
    x=w.read_group(t.groups(m['train'],0)[0],blocks,threading.Event())
    batchset=torch.from_numpy(x).cuda()
    del x
    perm=w.permutation(0)
    def batch(j):return batchset[perm[j*t.BATCH:(j+1)*t.BATCH]]
    with torch.no_grad():
        original=net(*speed.unpack(batch(0))[:4])
        net.final.copy_(torch.linspace(-.19,.19,256,device='cuda').reshape(8,32))
        enabled=net(*speed.unpack(batch(0))[:4])
        info['changed']=int((original!=enabled).sum())
        assert info['changed']>16000
    plain=t.nc.SageNet(kb=8,hidden=1024).cuda()
    plain.load_state_dict(net.state_dict())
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
            maxerr=(pred-ref).abs().max().item()
            assert torch.isfinite(pred).all() and maxerr<=.002,(j,qat,maxerr)
            def loss(p):return t.nc.loss_fn(p,g[4],g[5],torch.zeros_like(g[4]),t.LAM)
            l,r=loss(pred),loss(ref)
            l.backward()
            r.backward()
            grad={}
            for (name,a),(name2,b) in zip(net.named_parameters(),plain.named_parameters()):
                assert name==name2 and b.grad.norm().item()>1e-18
                grad[name]=float((a.grad-b.grad).norm()/b.grad.norm())
            assert len(grad)==7 and all(v<2e-5 for v in grad.values()),(j,qat,grad)
            records.append(dict(qat=qat,batch=j,loss=l.item(),reference_loss=r.item(),
                         exact=int((pred==ref).sum()),max_error_cp=maxerr,gradient_relative_error=grad))
            print('matched',j,qat,maxerr,max(grad.values()),flush=True)
    info.update(comparisons=records,predictions=len(records)*t.BATCH,
                exact_outputs=sum(r['exact'] for r in records),steps=0)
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
        assert info['deltas']['compared']['legal']==23859 and info['deltas']['direct']['queries']==25541
    t.RUN=t.ROOT/'run'
    timings=[]
    for qat in (False,True):
        net.qat=qat
        def run(i):
            net.zero_grad(set_to_none=True)
            result=speed.loss(net,batch(i))
            result.backward()
            return result
        for j in range(8):run(j)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        tick=time.perf_counter()
        for j in range(96):value=run(j+8)
        torch.cuda.synchronize()
        ms=1000*(time.perf_counter()-tick)/96
        assert math.isfinite(value.item()) and torch.cuda.max_memory_allocated()<4096*2**20
        timings.append(dict(qat=qat,ms=ms,peak_mib=torch.cuda.max_memory_allocated()/2**20))
        print(timings[-1],flush=True)
    assert not opt.state and not opt2.state
    assert all(torch.equal(a.cpu(),b) for a,b in zip(net.parameters(),restored.parameters()))
    info['timings']=timings
    t.atomic(t.ROOT/'preflight.json',info)
    print('Preflight passed. Zero optimizer updates.')
if __name__=='__main__':main()
