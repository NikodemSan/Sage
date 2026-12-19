import sys,os,time,json,hashlib,math,ctypes,msvcrt
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import numpy as np,torch
from torch import nn
import torch.nn.functional as F
torch.set_num_threads(1)
B=8192
H=64
seed=181226
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def atomic(obj,p):
    tmp=Path('partial.pt')
    torch.save(obj,tmp)
    os.replace(tmp,p)
class Policy(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder=nn.Linear(768,H)
        self.output=nn.Linear(H,768)
        nn.init.normal_(self.encoder.weight,0,.048)
        nn.init.constant_(self.encoder.bias,.3)
        nn.init.normal_(self.output.weight,0,.085)
        nn.init.zeros_(self.output.bias)
    def forward(self,x):
        mat=torch.zeros((len(x),769),device='cuda').scatter_(1,x[:,:32].long(),1.)
        h=self.encoder(mat[:,:768]).clamp(0,1)
        logits=self.output(h)
        m=x[:,32:].long()
        f=m>>6
        t=384+((f>>6)<<6)+(m&63)
        return (logits.gather(1,f)+logits.gather(1,t)).masked_fill(m==0,-1e6)
def export(net,name):
    d={k:v.detach().cpu().numpy() for k,v in net.named_parameters()}
    np.savez(name,w=d['encoder.weight'].T.copy(),b=d['encoder.bias'],head=d['output.weight'],bias=d['output.bias'])
@torch.no_grad()
def score(model,valid):
    stats=[]
    for x in valid.split(B):
        logits=model(x)
        loss=-F.log_softmax(logits,dim=1)[:,0]
        rank=(logits>logits[:,0:1]).sum(1)+1
        stats.append(torch.stack((loss,rank,rank<=1,rank<=3,(x[:,32:]>0).sum(1)),1))
    y=torch.cat(stats).cpu().numpy()
    return {k:dict(zip(('nll','rank','top1','top3','count'),map(float,v.mean(0)))) for k,v in [('all',y),*enumerate(np.split(y,3))]}
def train():
    assert torch.cuda.get_device_capability()==(7,5)
    assert not Path('result.json').exists()
    lock=open('busy.lock','a+b')
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    info=json.loads(Path('data.json').read_text())
    pin={'files':{f:sha(f) for f in ['data.json','train.py','PLAN.md']},'gpu':torch.cuda.get_device_name(0),'torch':str(torch.__version__),'python':sys.version.split()[0],'seed':seed,'B':B}
    for f,h in info['files'].items():assert sha(f)==h
    data={}
    print(pin,flush=True)
    for k,v in sorted(info['data'].items()):
        arr=np.fromfile(k+'.bin',dtype=np.int16).reshape(v['n'],96)
        assert hashlib.sha256(arr).hexdigest()==v['hash']
        data[k]=torch.from_numpy(arr)
    val=torch.cat([data[f'{i}-00'] for i in range(3)]).cuda()
    torch.manual_seed(seed)
    net=Policy().cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.006,weight_decay=.01,fused=True)
    aim=torch.zeros(B,dtype=torch.long,device='cuda')
    groups=[]
    rng=np.random.default_rng(seed)
    for _ in range(4):
        for j in rng.permutation([4,16,28,40,52,64,76,88]):
            groups.append([f'{i}-{j:02}' for i in range(3)])
    N=len(groups)*384
    start=0
    rec=[]
    if Path('resume.pt').exists():
        assert '--resume' in sys.argv
        a=torch.load('resume.pt',weights_only=False)
        assert a['pin']==pin
        net.load_state_dict(a['net'])
        opt.load_state_dict(a['opt'])
        start=a['step']
        rec=a['rec']
    else:
        assert '--resume' not in sys.argv
        boot=score(net,val)
        print('initial',boot['all'],flush=True)
        Path('initial.json').write_text(json.dumps(boot,indent=1))
    ts=time.monotonic()
    def checkpoint(step):
        atomic(dict(pin=pin,step=step,net=net.state_dict(),opt=opt.state_dict(),rec=rec),'resume.pt')
    for g,keys in enumerate(groups):
        if (g+1)*384<=start: continue
        x=torch.cat([data[k].cuda() for k in keys])
        gen=torch.Generator(device='cuda').manual_seed(1000+seed+g)
        order=torch.randperm(len(x),device='cuda',generator=gen)
        lossavg=torch.zeros((),device='cuda')
        for j,ii in enumerate(order.split(B)):
            step=384*g+j
            if step<start:continue
            if (j%16==0) and Path('pause.request').exists():
                checkpoint(step)
                print('paused at',step,flush=True)
                return
            lr=.00008+.00592*.5*(1+math.cos(math.pi*step/N))
            opt.param_groups[0]['lr']=lr
            opt.zero_grad(set_to_none=True)
            z=net(x.index_select(0,ii))
            loss=F.cross_entropy(z,aim)
            loss.backward()
            opt.step()
            lossavg+=loss.detach()
        lossval=float(lossavg.item()/(step+1-max(start,g*384)))
        assert np.isfinite(lossval)
        print(g+1,step+1,round(lossval,5),round(time.monotonic()-ts,1),flush=True)
        del x
        if (g+1)%8==0:
            a=score(net,val)
            rec.append(a)
            print('val',a['all'],flush=True)
            export(net,'epoch%d.npz'%len(rec))
        checkpoint(step+1)
    assert len(rec)==4
    pin.update(n=N,rows=N*B,results=rec,sha=sha('epoch4.npz'),peak=torch.cuda.max_memory_allocated())
    Path('result.json').write_text(json.dumps(pin,indent=1))
if __name__=='__main__':train()
