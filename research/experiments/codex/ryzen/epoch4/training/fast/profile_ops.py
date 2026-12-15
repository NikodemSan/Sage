from compare import *
t.hardware()
d=t.Inputs()
x=torch.from_numpy(t.read_block(t.read('data/3-00.json'))).cuda()[:t.BATCH]
net=t.nc.SageNet().cuda()
def profile():
    labels=[]
    es=[]
    def mark(n):
        e=torch.cuda.Event(enable_timing=True)
        e.record()
        es.append(e)
        if n:labels.append(n)
    mark('')
    a,b,base,bk,sc,r=d.unpack(x)
    ids=torch.cat((a,b))
    mark('unpack')
    q=sparse.Sparse.apply(ids,net.w1)
    mark('read')
    y=(q+net.b1).clamp(0,1).square()
    z=torch.cat(y.chunk(2),1)
    mark('clamp')
    pred=base+400*((z*net.w2[bk]).sum(1)+net.b2[bk])
    loss=t.nc.loss_fn(pred,sc,r,torch.zeros_like(sc),t.LAM)
    mark('head')
    u=torch.autograd.grad(loss,(z,net.w2,net.b2))
    mark('head_back')
    g=torch.autograd.grad(z,(q,net.b1),u[0])
    mark('clamp_back')
    w=torch.autograd.grad(q,net.w1,g[0])
    mark('add')
    torch.cuda.synchronize()
    return dict(zip(labels,[a.elapsed_time(b) for a,b in zip(es,es[1:])]))
for i in range(12):
    out=profile()
    if i>8:print(out)
