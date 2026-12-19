"""No optimizer steps. Check the full training contract before freezing."""
from pathlib import Path
import sys,threading,time,json,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent/'fast'))
import worker as w
from worker import t,sparse,torch,np
import parity,pair_index

def compare(ids):
    want,counts=pair_index.pairs(ids.cpu().numpy())
    got=sparse.active_rows(ids).cpu().numpy()
    assert np.array_equal(counts,got[:,127])
    mask=np.arange(want.shape[1])[None,:]<counts[:,None]
    assert np.array_equal(want[mask],got[:,:want.shape[1]][mask])
    return torch.from_numpy(want).cuda(),dict(active=int(counts.sum()),maximum=int(counts.max()),minimum=int(counts.min()))

def synthetic():
    # All edges, padding-only, 16-pawn concentrated structures, both orientations.
    import itertools
    rows=np.full((32768,32),6144,np.int64)
    coords=[i+colour*384 for colour in range(2) for i in range(8,56)]
    for n,(a,b) in enumerate(itertools.combinations(coords,2)):
        if a%64!=b%64: rows[n,:2]=[a,b]
    rows[-1,:16]=[8*f+j for f in range(1,7) for j in range(3)][:16]
    rows[-2,:16]=[8*f+j+384*(j%2) for f in range(1,7) for j in range(3)][:16]
    ids,obs=compare(torch.from_numpy(rows).cuda())
    assert set(ids.unique().tolist())==set(range(1489))
    return obs

def main():
    info=t.hardware()
    m=t.read(t.D/'manifest.json')
    blocks=t.read(w.H/'blocks.json')
    for ep in range(4):
        groups=t.groups(m['train'],ep)
        files=[r['file'] for g in groups for r in g]
        assert len(groups)==96 and len(files)==len(set(files))==288 and set(files)==set(blocks)
        assert all(name.startswith(str(i%3)+'-') for i,name in enumerate(files))
    assert 4*len(groups)*w.GROUP==198144 and m['positions']==811597824
    speed=sparse.FastInputs(t)
    plain_inputs=t.Inputs()
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=8,hidden=512).cuda()
    assert int(torch.count_nonzero(net.pair))==0
    v=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    info['scratch_init_loss']=t.validate(net,speed,v)
    parent=t.ROOT.parent/'net4-width512'
    assert info['scratch_init_loss']==t.read(parent/'preflight.json')['scratch_init_loss']
    info['synthetic']=synthetic()
    print('initialization and edge IDs',info,flush=True)
    x=w.read_group(t.groups(m['train'],0)[0],blocks,threading.Event())
    batchset=torch.from_numpy(x).cuda()
    del x
    perm=w.permutation(0)
    # Zero pair weights must leave every scratch prediction unchanged.
    rows=batchset[perm[:t.BATCH]]
    a,b,c,h=speed.unpack(rows)[:4]
    with torch.no_grad():
        original=(torch.cat((net.w1,net.w1.new_zeros((1,512))))[torch.cat((a,b))[:1024]].sum(1))
        combined=sparse.PairSparse.apply(torch.cat((a,b)),net.w1,net.pair)
        assert torch.equal(original,combined[:1024])
        for i in range(0,32768,1024):
            orig=torch.cat((net.w1,net.w1.new_zeros((1,512))))[torch.cat((a,b))[i:i+1024]].sum(1)
            assert torch.equal(orig,combined[i:i+1024])
        net.pair.normal_(0,.009)
    del original,combined,orig
    plain=t.nc.SageNet(kb=8,hidden=512).cuda()
    plain.load_state_dict(net.state_dict())
    records=[]
    for qat in (False,True):
        net.qat=plain.qat=qat
        for j in (0,175,515):
            rows=batchset[perm[j*t.BATCH:(j+1)*t.BATCH]]
            dense=torch.nn.functional.pad(rows,(4,0))
            f=plain_inputs.unpack(dense)
            g=speed.unpack(rows)
            assert all(torch.equal(a,b) for a,b in zip(f,g))
            ids,counts=compare(torch.cat(g[:2]))
            net.zero_grad(set_to_none=True)
            plain.zero_grad(set_to_none=True)
            pred=net(*g[:4])
            def dumb(i):
                idx=torch.cat([ids[i:i+1024],ids[16384+i:16384+i+1024]])
                return plain(*(a[i:i+1024] for a in f[:4]),idx)
            ref=torch.cat([dumb(i) for i in range(0,t.BATCH,1024)])
            assert torch.isfinite(pred).all() and torch.equal(pred,ref),(j,qat,(pred-ref).abs().max().item())
            def loss(p):return t.nc.loss_fn(p,g[4],g[5],torch.zeros_like(g[4]),t.LAM)
            l,r=loss(pred),loss(ref)
            assert torch.equal(l,r)
            l.backward()
            r.backward()
            assert len(list(net.parameters()))==5
            grad=[float((a.grad-b.grad).norm()/b.grad.norm().clamp_min(1e-18)) for a,b in zip(net.parameters(),plain.parameters())]
            assert net.pair.grad.norm().item()>0 and max(grad)<5e-6,grad
            records.append(dict(qat=qat,batch=j,loss=l.item(),gradient_relative_error=grad,**counts))
            print('matched',j,qat,max(grad),counts,flush=True)
    info.update(comparisons=records,exact_outputs=len(records)*t.BATCH,steps=0)
    del plain,ref,pred,batchset,perm
    net.zero_grad(set_to_none=True)
    torch.cuda.empty_cache()
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    with tempfile.TemporaryDirectory(dir=t.ROOT) as tmp:
        t.RUN=Path(tmp)
        w.save(net,opt,0,'preflight',[])
        fresh=t.nc.SageNet(kb=8,hidden=512)
        assert w.restore(fresh,torch.optim.Adam(fresh.parameters()),t.RUN/'resume.pt','preflight')==(0,[])
        assert all(torch.equal(x.cpu(),y) for x,y in zip(net.parameters(),fresh.parameters()))
        path=t.RUN/'preflight.npz'
        bound=t.nc.export_npz(fresh,path)
        assert bound<2**30
        info['integer_bound']=bound
        info['parity']=parity.measure(path)
        import deltas
        info['deltas']=deltas.verify(path)
        assert info['parity']['sha256']==info['deltas']['weights']
    info['peak_cuda_bytes']=torch.cuda.max_memory_allocated()
    t.atomic(Path('preflight.json'),info)
    print(info['parity'],info['deltas'],info['peak_cuda_bytes'],flush=True)
if __name__=='__main__':main()
