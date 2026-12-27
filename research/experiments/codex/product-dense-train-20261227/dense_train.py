"""Separate FP32 implementations of the reference and fused dense readout."""
import torch
from torch import nn

def initialise(net):
    net.projection=nn.Parameter(torch.randn(8,8,1024)*(1/32))
    net.offset=nn.Parameter(torch.full((8,8),.25))
    net.final=nn.Parameter(torch.zeros(8,8))

@torch.no_grad()
def constrain(net):
    net.projection.clamp_(-127/256,127/256)
    net.offset.clamp_(-2.,2.)
    net.final.clamp_(-7.9,7.9)

def grid(x):
    """Nearest even forward, straight-through reverse."""
    return x+(torch.round(x)-x).detach()

def accelerated(net,x,bk):
    # All 64 rows are one SGEMM. Only the chosen eight get a gradient.
    # FP32 sums of 1024 signed products bounded by 127**2 are exact.
    p,b,v=net.projection,net.offset,net.final
    if net.qat:
        p=grid(p*256)
        b=grid(b.double()*32640).float()
        v=grid(v*4096)/4096
    h=torch.nn.functional.linear(x,p.view(64,1024)).view(-1,8,8)
    h=h.gather(1,bk.view(-1,1,1).expand(-1,1,8)).squeeze(1)+b[bk]
    if net.qat:
        h=(h/128).clamp(0,255)
        h=(h+(torch.floor(h+0.5)-h).detach())/255
    else:
        h=h.clamp(0,1)
    return (h.square()*v[bk]).sum(1)

def reference(net,a,bk):
    """Direct gather and reduction without a custom backward or matrix multiply."""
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
    # One unit at a time to keep the dense reference comfortably in VRAM.
    z=torch.stack([(f*p[:,j,:][bk]).sum(1) for j in range(8)],dim=1)+b[bk]
    if net.qat:
        code=torch.clamp(torch.floor((z.detach()+64)/128),0,255)
        result=(z/128).clamp(0,255)
        z=(code+(result-result.detach()))/255
    else:
        z=z.clamp(0,1)
    return values,(v[bk]*z*z).sum(1)
