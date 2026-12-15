"""No updates. Compare score, input and gradient parity and first shuffled group throughput."""
from compare import *
import worker as w,threading
def main():
    info=t.hardware()
    plain=t.nc.SageNet().cuda()
    fast=sparse.model_class(t.nc.SageNet,'fused')().cuda()
    orig=t.Inputs()
    d=sparse.FastInputs(t)
    v=torch.from_numpy(t.read_block(t.read(t.D/'3-00.json'))).cuda()
    m=t.read('data/manifest.json')
    groups=t.groups(m['train'],0)
    blocks=t.read(here/'blocks.json')
    start=time.perf_counter()
    x=w.read_group(groups[0],blocks,threading.Event())
    gpu=torch.from_numpy(x).cuda()
    perm=w.permutation(0)
    torch.cuda.synchronize()
    info.update(first_load=time.perf_counter()-start,cache_bytes=sum(r['length'] for r in blocks.values()))
    print(info,flush=True)
    records=[]
    for mode in ('init','pin','pin_qat','init_qat'):
        if mode=='pin':t.nc.load_npz_into(plain,'weights.npz')
        if mode=='init_qat':plain=t.nc.SageNet().cuda()
        fast.load_state_dict(plain.state_dict())
        fast.qat=plain.qat=mode.endswith('qat')
        mask=v[:,4:].contiguous()
        a=t.validate(plain,orig,v)
        b=t.validate(fast,d,mask)
        assert a==b
        if mode=='init':assert a==t.read('check.json')['scratch_init_loss']
        if mode=='pin':assert a==t.read('check.json')['pin_val_loss']
        grad=[]
        def test(x,y,back):
            left=orig.unpack(x)
            right=d.unpack(y)
            assert all(torch.equal(l,r) for l,r in zip(left,right))
            with torch.no_grad():
                out=plain(*left[:4])
                other=fast(*right[:4])
                assert torch.isfinite(other).all() and torch.equal(other,out)
            if back:
                _,l=once(plain,x,orig)
                _,r=once(fast,y,d)
                assert torch.equal(l,r)
                diffs=compare(grads(fast),grads(plain))
                assert max(g['rel'] for g in diffs)<5e-6,diffs
                grad.append(diffs)
        for j,(xx,yy) in enumerate(zip(v.split(t.BATCH),mask.split(t.BATCH))):test(xx,yy,j in (0,8))
        for j in (0,127,258,515):
            yy=gpu[perm[j*t.BATCH:(j+1)*t.BATCH]]
            test(torch.nn.functional.pad(yy,(4,0)),yy,True)
        records.append(dict(mode=mode,loss=a,grad=grad,positions=len(v)+4*t.BATCH))
        print(mode,a,max(q['rel'] for diff in grad for q in diff),flush=True)
    info.update(records=records)
    t.atomic(here/'verified.json',info)
if __name__=='__main__':main()
