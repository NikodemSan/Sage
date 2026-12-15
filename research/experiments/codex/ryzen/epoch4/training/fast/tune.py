from compare import *
import worker as w,threading
t.hardware()
net=t.nc.SageNet().cuda()
t.nc.load_npz_into(net,'weights.npz')
m=t.read('data/manifest.json')
g=t.groups(m['train'],0)
buf=torch.from_numpy(w.read_group(g[2],t.read(here/'blocks.json'),threading.Event())).cuda()
ids=w.permutation(2).split(t.BATCH)
d=sparse.FastInputs(t)
xs=[torch.cat(d.unpack(buf[k])[:2]) for k in ids[:12]]
run=sparse.kernels()
y=net.w1.detach()
grad=torch.rand((32768,256),device='cuda')-.5
grad[grad<.0]=0
out=torch.empty_like(grad)
dw=torch.zeros_like(y)
def timed(name,idx):
    if name.startswith('read'):run(name,*( (16384,128) if name=='read_four' else (32768,256)),idx,y,out)
    else:
        dw.zero_()
        run(name,32768,256,idx,grad,dw)
for i in range(100):timed('read_rows',xs[i%12])
res={}
for name in ['read_rows','read_four','read_short','add_rows','skip_zero']:
    timed(name,xs[0])
    if name=='read_rows':target=out.clone()
    if name=='add_rows':ref=dw.clone()
    if name.startswith('read'):assert torch.equal(out,target)
    else:assert float((dw-ref).norm()/ref.norm())<5e-6
    times=[]
    for i in range(5):
        torch.cuda.synchronize()
        start=time.perf_counter()
        for x in xs:timed(name,x)
        torch.cuda.synchronize()
        times.append((time.perf_counter()-start)*1000/len(xs))
    print(name,statistics.median(times),flush=True)
    res[name]=times
t.atomic(here/'tune.json',res)
