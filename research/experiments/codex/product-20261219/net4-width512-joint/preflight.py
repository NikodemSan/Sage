"""Run forward, gradient, export and restore diagnostics only. No optimizer updates."""
from pathlib import Path
import sys, tempfile, subprocess, threading, time, json, importlib.util, math
sys.path.insert(0,str(Path(__file__).resolve().parent/'fast'))
import worker as w
from worker import t, sparse, torch, np, cache
import parity,shutil,os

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
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=8,hidden=512).cuda()
    plain=t.nc.SageNet(kb=8,hidden=512).cuda()
    plain.load_state_dict(net.state_dict())
    validation=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    info['scratch_init_loss']=t.validate(net,speed,validation)
    print('validation at initialization',info)
    x=w.read_group(t.groups(m['train'],0)[0],blocks,threading.Event())
    batchset=torch.from_numpy(x).cuda()
    del x
    perm=w.permutation(0)
    def batch(j):return batchset[perm[j*t.BATCH:(j+1)*t.BATCH]]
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
            max_cp=float(abs(pred-ref).max().detach())
            assert torch.isfinite(pred).all() and max_cp<0.0005,(j,qat,max_cp)
            def loss(p):return t.nc.loss_fn(p,g[4],g[5],torch.zeros_like(g[4]),t.LAM)
            l,r=loss(pred),loss(ref)
            torch.testing.assert_close(l,r,rtol=1e-6,atol=1e-9)
            l.backward()
            r.backward()
            grad=[float((a.grad-b.grad).norm()/b.grad.norm().clamp_min(1e-18)) for a,b in zip(net.parameters(),plain.parameters())]
            assert max(grad)<2e-5,grad
            records.append(dict(max_cp=max_cp,qat=qat,batch=j,loss=l.item(),gradient_relative_error=grad))
            print('matched',j,qat,max(grad))
    info.update(comparisons=records,checked_outputs=len(records)*t.BATCH,steps=0)
    del plain,ref,pred
    torch.cuda.empty_cache()
    net.zero_grad(set_to_none=True)
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    with tempfile.TemporaryDirectory(dir=t.ROOT) as tmp:
        t.RUN=Path(tmp)
        w.save(net,opt,0,'fixture',[])
        restored=t.nc.SageNet(kb=8,hidden=512)
        opt2=torch.optim.Adam(restored.parameters(),lr=.002)
        assert w.restore(restored,opt2,t.RUN/'resume.pt','fixture')==(0,[])
        t.export(net,0,0,[info['scratch_init_loss']],'fixture')
        path=t.RUN/'epoch-0.npz'
        info['bytes']=path.stat().st_size
        with np.load(path) as z:
            assert z['j1'].shape==(8,3,1024)
        for source in (t.ROOT/'timing/tail').glob('*.py'):shutil.copyfile(source,t.RUN/source.name)
        shutil.copyfile(path,t.RUN/'weights.npz')
        result=subprocess.run([shutil.which('python'),'-B','-c',
            'import time,json; t=time.perf_counter(); import agent; sec=time.perf_counter()-t; e=agent.ENGINE; assert e.w2[8200]==3; m=e.search(agent.chess.STARTING_FEN,60000,60000,max_depth=6,allow_rescue=False); assert m[2]==6; print(json.dumps(dict(seconds=sec,search=m,sha=agent.WEIGHTS)))'],
            cwd=t.RUN,env=dict(os.environ,SAGE_NUMBA_CACHE='0'),capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stderr)
        info['agent']=json.loads(result.stdout.strip().splitlines()[-1])
        print(info['agent'])
        assert info['agent']['sha']==t.sha(path) and info['agent']['seconds']<30
        info['parity']=parity.measure(path)
        assert info['parity']['exact']==837
        subprocess.run([sys.executable,'-B','deltas.py',str(path),str(t.RUN/'delta.json')],check=True)
        info['deltas']=t.read(t.RUN/'delta.json')
        assert info['deltas']['compared']['legal']==23859
    t.RUN=t.ROOT/'run'
    timings=[]
    for trial in range(2):
        for width,model,d in [(512,net,speed)]:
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
