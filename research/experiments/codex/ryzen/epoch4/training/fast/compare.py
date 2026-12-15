import sys,time,json,statistics
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import train_cuda as t
import torch
import sparse
def once(net,x,d):
    net.zero_grad(set_to_none=True)
    a,b,base,bk,sc,r=d.unpack(x)
    pred=net(a,b,base,bk)
    loss=t.nc.loss_fn(pred,sc,r,torch.zeros_like(sc),t.LAM)
    loss.backward()
    return pred.detach(),loss.detach()
def grads(net):return [v.grad.clone() for v in net.parameters()]
def compare(l,r):
    return [dict(rel=float((x-y).norm()/y.norm().clamp_min(1e-18)),max=float((x-y).abs().max())) for x,y in zip(l,r)]
def main():
    status=t.hardware()
    d=t.Inputs()
    batch=torch.from_numpy(t.read_block(t.read('data/3-00.json'))).cuda()
    perm=torch.randperm(len(batch),device='cuda')
    x=batch[perm[:t.BATCH]]
    standard=t.nc.SageNet().cuda()
    records=[]
    for qat in [False,True]:
        if qat:t.nc.load_npz_into(standard,'weights.npz')
        standard.qat=qat
        target,loss=once(standard,x,d)
        ref=grads(standard)
        for method in ['original','pads','bag','sparse','fused']:
            dd=sparse.FastInputs(t) if method=='fused' else d
            data=batch[:,4:].contiguous() if method=='fused' else batch
            cur=data[perm[:t.BATCH]]
            assert all(torch.equal(a,b) for a,b in zip(d.unpack(x),dd.unpack(cur)))
            net=standard if method=='original' else sparse.model_class(t.nc.SageNet,method)().cuda()
            net.load_state_dict(standard.state_dict())
            net.qat=qat
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            y,l=once(net,cur,dd)
            diff=compare(grads(net),ref)
            if method=='fused':
                assert torch.equal(y,target) and torch.equal(l,loss) and max(g['rel'] for g in diff)<5e-6
                for _ in range(48):once(net,cur,dd)
            counts=3 if method=='original' else 10
            times=[]
            torch.cuda.synchronize()
            for i in range(counts):
                s=time.perf_counter()
                once(net,data[perm[i*t.BATCH:(i+1)*t.BATCH]],dd)
                torch.cuda.synchronize()
                times.append(1000*(time.perf_counter()-s))
            rec=dict(method=method,qat=qat,ms=statistics.median(times),times=times,mib=torch.cuda.max_memory_allocated()/2**20,
                     mismatched=int((y!=target).sum()),max_cp=float((y-target).abs().max()),loss_diff=float(abs(l-loss)),grad=diff)
            records.append(rec)
            print(method,qat,rec['ms'],rec['mib'],rec['mismatched'],rec['max_cp'],[g['rel'] for g in diff],flush=True)
            t.atomic(here/'compare.json',dict(**status,records=records))
if __name__=='__main__':main()
