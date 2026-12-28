"""Position-dependent policy and an independently fitted control. No value labels."""
import math
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np

WIDTH=192
CATEGORIES=4536
QA=512
QB=1024
S=QA*QB

def codes(rows):
    a=rows[:,16:].long()
    return a,a>>15,(a>>12)&7,(a>>6)&63,a&63

def actions(rows,scores,delta,contact):
    a,c,k,f,t=codes(rows)
    b=scores.gather(1,k*64+f)+scores.gather(1,384+k*64+t)
    b=b+delta[a&4095]+contact[c]
    return b.masked_fill(a==0,-10000.)

def one_hot(rows):
    ids=rows[:,:16].contiguous().view(torch.int16).long()
    x=torch.zeros(len(rows),1568,device=rows.device,dtype=torch.float32)
    x.scatter_(1,ids,1.)
    return x[:,:1536]

def ste(v,scale,qat):
    if qat:return v+((v*scale).round()/scale-v).detach()
    return v

class Bias(nn.Module):
    def __init__(self):
        super().__init__()
        self.square=nn.Parameter(torch.zeros(768))
        self.delta=nn.Parameter(torch.zeros(4096))
        self.contact=nn.Parameter(torch.zeros(CATEGORIES))
    def forward(self,rows):
        return actions(rows,self.square.expand(len(rows),-1),self.delta,self.contact)

class Policy(Bias):
    def __init__(self):
        super().__init__()
        self.embedding=nn.Parameter(torch.randn(1536,WIDTH)*.055)
        self.offset=nn.Parameter(torch.full((WIDTH,),.16))
        self.proj=nn.Parameter(torch.randn(768,WIDTH)*.035)

    def forward(self,rows,qat):
        w=ste(self.embedding,QA,qat)
        b=ste(self.offset,QA,qat)
        x=(one_hot(rows)@w+b).clamp(0,1)
        v=F.linear(x,ste(self.proj,QB,qat),ste(self.square,S,qat))
        return actions(rows,v,ste(self.delta,S,qat),ste(self.contact,S,qat))

    @torch.no_grad()
    def clip(self):
        for x in (self.embedding,self.offset):x.clamp_(-3,3)
        self.proj.clamp_(-6,6)
        for x in (self.square,self.delta,self.contact):x.clamp_(-10,10)

    @torch.no_grad()
    def quantize(self):
        out={}
        for k,p in self.named_parameters():
            scale=QA if k in ('embedding','offset') else QB if k=='proj' else S
            x=p.detach().cpu().numpy().astype(np.float64)
            assert np.isfinite(x).all()
            x=np.rint(x*scale)
            dtype=np.int16 if scale!=S else np.int32
            out[k]=x.astype(dtype)
            assert np.array_equal(out[k],x)
        assert S*(2*WIDTH*6+4*10)<2**31
        assert 33*3*QA<2**31
        return out

def reference(rows,arr):
    # Slow independent scalar sums for the two sparse reductions.
    n=len(rows)
    y=np.full((n,64),-10000.,np.float64)
    for i,row in enumerate(rows):
        h=arr['offset'].astype(np.int64)
        for sq in row.view(np.int16)[:32]:
            if sq!=1536:h+=arr['embedding'][sq]
        h=h.clip(0,QA)
        for j,code in enumerate(row[16:].tolist()):
            if not code:break
            c,r=divmod(code,32768)
            k,ft=divmod(r,4096)
            f,t=divmod(ft,64)
            v=int(arr['contact'][c])+int(arr['delta'][ft])
            for a in (k*64+f,384+k*64+t):
                v+=int(arr['square'][a])+int(h@arr['proj'][a])
            y[i,j]=v/S
    return y

def losses(y):
    return torch.logsumexp(y,dim=1)-y[:,0]
