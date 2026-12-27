"""Separate FP32 implementations of the reference and fused dense readout."""
import torch
from torch import nn

def initialise(net):
    net.projection=nn.Parameter(torch.randn(8,8,1024)*(1/32))
    net.offset=nn.Parameter(torch.full((8,32),.25))
    net.final=nn.Parameter(torch.zeros(8,32))

@torch.no_grad()
def constrain(net):
    net.projection.clamp_(-127/256,127/256)
    net.offset.clamp_(-2.,2.)
    net.final.clamp_(-7.9,7.9)

def grid(x):
    """Nearest even forward, straight-through reverse."""
    return x+(torch.round(x)-x).detach()

def accelerated(net,x,bk):
    # Four disjoint products per row. The four signed sums cover every
    # feature exactly once, so FP32 is exact on the deployment grid.
    p,b,v=net.projection,net.offset,net.final
    if net.qat:
        p=grid(p*256)
        b=grid(b.double()*32640).float()
        v=grid(v*4096)/4096
    groups=x.view(-1,32,4,8).permute(2,0,1,3).reshape(4,-1,256)
    weights=p.view(64,32,4,8).permute(2,0,1,3).reshape(4,64,256)
    raw=torch.bmm(groups,weights.transpose(1,2))
    ids=8*bk[:,None]+torch.arange(8,device=bk.device)
    a1,b1,c1,d1=raw.gather(2,ids.expand(4,-1,-1)).unbind(0)
    a2,b2,c2,d2=a1+c1,b1+d1,a1-c1,b1-d1
    h=torch.cat((a2+b2,a2-b2,c2+d2,c2-d2),dim=1)+b[bk]
    if net.qat:
        h=(h/128).clamp(0,255)
        h=(h+(torch.floor(h+0.5)-h).detach())/255
    else:
        h=h.clamp(0,1)
    return (h.square()*v[bk]).sum(1)

def reference(net,a,bk):
    """Direct gather and reduction with an explicit sign matrix."""
    p,b,v=net.projection,net.offset,net.final
    x,y=a.clamp(0,1).chunk(2,dim=1)
    u,w=x.chunk(2,dim=0)
    l,r=y.chunk(2,dim=0)
    first=torch.cat((u,w),dim=1)
    second=torch.cat((l,r),dim=1)
    values=first*second
    f=values
    if net.qat:
        integer=(first.detach()*255).round()*(second.detach()*255).round()
        codes=torch.floor(integer/512)
        f=codes+(values-values.detach())*127.5
        p=p.detach().mul(256).round()+(p-p.detach())*256
        b=(b.detach().double()*32640).round().float()+(b-b.detach())*32640
        v=net._ste(v,4096)
    # Construct all four signs explicitly from the group subtotals.
    transform=f.new_tensor([[1,1,1,1],[1,-1,1,-1],[1,1,-1,-1],[1,-1,-1,1]])
    columns=[]
    for j in range(8):
        tmp=(f*p[:,j,:][bk]).reshape(-1,32,4,8)
        columns.append(tmp.sum((1,3)))
    z=(transform @ torch.stack(columns,dim=2)).reshape(-1,32)+b[bk]
    if net.qat:
        code=torch.clamp(torch.floor((z.detach()+64)/128),0,255)
        result=(z/128).clamp(0,255)
        z=(code+(result-result.detach()))/255
    else:
        z=z.clamp(0,1)
    return values,(v[bk]*z*z).sum(1)
