"""Paired disposable optimizer steps on invented non-chess rows. No data or checkpoint access."""
from compare import *
import worker as w
def main():
    info=t.hardware()
    a=t.nc.SageNet().cuda()
    b=sparse.model_class(t.nc.SageNet,'fused')().cuda()
    b.load_state_dict(a.state_dict())
    oa=torch.optim.Adam(a.parameters(),lr=.002)
    ob=torch.optim.Adam(b.parameters(),lr=.002)
    old=t.Inputs()
    fast=sparse.FastInputs(t)
    records=[]
    for j in range(16):
        fake=torch.randint(768,(t.BATCH,40),device='cuda',dtype=torch.int16)
        fake[:,4:36].masked_fill_(torch.arange(32,device='cuda')[None,:]>=torch.randint(5,32,(t.BATCH,1),device='cuda'),768)
        fake[:,36]=torch.randint(-2000,2001,(t.BATCH,),device='cuda')
        fake[:,38]=(fake[:,38]&63)+((fake[:,37]&63)*256)
        fake[:,39]=(fake[:,39]&1)+(fake[:,3]%3-1)*256
        step=j if j<8 else 37152+j-8
        l=w.apply_step(a,oa,old,fake,step,49536)
        r=w.apply_step(b,ob,fast,fake[:,4:].contiguous(),step,49536)
        with torch.no_grad():
            dp=compare(b.parameters(),a.parameters())
            rel=max(float((x-y).norm()) for x,y in zip(a.parameters(),b.parameters()))/float(a.w1.norm())
            records.append(dict(step=step,reference=float(l),candidate=float(r),norm_delta=rel,layers=dp))
            assert torch.isfinite(r) and abs(float(l-r))<1e-5 and rel<1e-4
    print(max(abs(r['candidate']-r['reference']) for r in records),max(r['norm_delta'] for r in records))
    t.atomic(here/'trajectory.json',dict(**info,records=records))
if __name__=='__main__':main()
