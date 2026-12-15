"""Time real-data gradients without updating Sage. Adam and clipping on a separate dummy only."""
from compare import *
import worker as w,threading
def main():
    info=t.hardware()
    d=sparse.FastInputs(t)
    net=sparse.model_class(t.nc.SageNet,'fused')().cuda()
    m=t.read('data/manifest.json')
    g=t.groups(m['train'],0)
    blocks=t.read(here/'blocks.json')
    group=torch.from_numpy(w.read_group(g[1],blocks,threading.Event())).cuda()
    ids=w.permutation(1).split(t.BATCH)
    state=[]
    for qat in (False,True):
        net.qat=qat
        for mode in ('default','fused'):
            dummy=t.nc.SageNet().cuda()
            opt=torch.optim.Adam(dummy.parameters(),lr=.002,**({'fused':True} if mode=='fused' else {}))
            for param in dummy.parameters():param.grad=torch.rand_like(param)
            timing=[]
            for j in range(240):
                if j==40:
                    torch.cuda.synchronize()
                    then=time.monotonic()
                events=[torch.cuda.Event(enable_timing=True) for _ in range(4)]
                events[0].record()
                net.zero_grad(set_to_none=True)
                loss=d.loss(net,group[ids[j]])
                events[1].record()
                loss.backward()
                events[2].record()
                opt.step()
                dummy.clip()
                events[3].record()
                if j>=40:timing.append(events)
                if j%64==0:assert torch.isfinite(loss)
            torch.cuda.synchronize()
            total=(time.monotonic()-then)*1000/len(timing)
            records=[[a.elapsed_time(b) for a,b in zip(e,e[1:])] for e in timing]
            rec=dict(mode=mode,qat=qat,total_ms=total,median_ms=t.np.median(records,axis=0).tolist())
            state.append(rec)
            print(rec,flush=True)
    t.atomic(here/'time_ops.json',dict(**info,records=state))
if __name__=='__main__':main()
