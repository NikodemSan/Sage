"""Single fit from a fixed selection, with frame-boundary recovery."""
from pathlib import Path
import os,sys,json,math,time,hashlib,platform
from concurrent.futures import ThreadPoolExecutor
from random import Random
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[k]='1'
R=Path(__file__).resolve().parent
D=R.parent/'net4-product-policy-data'
sys.path.insert(0,str(R))
import numpy as np,torch,zstandard as zstd
from model import Policy,Bias,losses,reference,S
assert __debug__ and sys.version_info[:3]==(3,12,10)
SEED=29122671
BATCH=8192
EPOCHS=2

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())

def put(p,d):
    tmp=p.with_suffix('.tmp')
    tmp.write_bytes((json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
    tmp.replace(p)

def load(item):
    p=D/'private'/item['id']/'block.zst'
    raw=p.read_bytes()
    assert len(raw)==item['length'] and hashlib.sha256(raw).hexdigest()==item['sha']
    blob=zstd.ZstdDecompressor().decompress(raw)
    assert len(blob)==item['rows']*320 and hashlib.sha256(blob).hexdigest()==item['plain']
    return np.frombuffer(bytearray(blob),'<i4').reshape(-1,80)

def setup():
    torch.set_num_threads(1)
    torch.manual_seed(SEED)
    torch.backends.cuda.matmul.allow_tf32=False
    meta=read(D/'data.json')
    assert sha(D/'build.json')==meta['lock']
    for k,v in read(D/'build.json')['sources'].items():assert sha(D/k)==v
    frames=meta['frames']
    fit=[x for x in frames if x['split']=='fit']
    check=[x for x in frames if x['split']=='check']
    assert len(fit)==92 and len(check)==4 and len(frames)==96
    queue=[]
    for epoch in range(EPOCHS):
        order=list(fit)
        Random(SEED+epoch).shuffle(order)
        queue+=order
    steps=sum((x['rows']+BATCH-1)//BATCH for x in queue)
    frozen=dict(python=platform.python_version(),torch=str(torch.__version__),cuda=torch.version.cuda,
        device=torch.cuda.get_device_name(),numpy=np.__version__,zstandard=zstd.__version__,
        seed=SEED,batch=BATCH,epochs=EPOCHS,steps=steps,training_rows=sum(d['rows'] for d in queue),
        input=sha(D/'data.json'),lock=meta['lock'],order=[x['id'] for x in queue],
        code={k:sha(R/k) for k in ['model.py','train.py','PLAN.md']})
    return queue,check,frozen

def init():
    return Policy().cuda(),Bias().cuda()

def parity(net,a):
    q=torch.from_numpy(a).cuda()
    y=net(q,True).detach().cpu().numpy()
    r=reference(a,net.quantize())
    err=float(np.abs(y-r).max())
    assert err<.0001,err
    return dict(rows=len(a),moves=int((a[:,16:]!=0).sum()),max_abs=err)

def preflight():
    queue,check,lock=setup()
    assert not (R/'seal.json').exists() and not (R/'run').exists()
    net,ctrl=init()
    a=load(check[0])[:1024].copy()
    # Verify both the action gather and gradients against explicit per-action logits.
    match=parity(net,a)
    rows=torch.from_numpy(a).cuda()
    first=net(rows,False)
    expr=losses(first).mean()
    params=tuple(net.parameters())
    g1=torch.autograd.grad(expr,params)
    pcs=rows[:,:16].contiguous().view(torch.int16).long()
    h=(torch.nn.functional.pad(net.embedding,(0,0,0,1))[pcs].sum(1)+net.offset).clamp(0,1)
    rid,mv=torch.where(rows[:,16:]!=0)
    codes=rows[rid,16+mv].long()
    fr=(codes//4096%8)*64+codes//64%64
    to=384+(codes//4096%8)*64+codes%64
    actual=(h[rid]*(net.proj[fr]+net.proj[to])).sum(1)
    actual=actual+net.square[fr]+net.square[to]+net.delta[codes%4096]+net.contact[codes//32768]
    alt=torch.full_like(first,-10000.)
    alt[rid,mv]=actual
    ref=torch.nn.functional.cross_entropy(alt,torch.zeros(len(rows),dtype=torch.long,device='cuda'))
    g2=torch.autograd.grad(ref,params)
    errors=[float((a-b).norm()/b.norm().clamp_min(1e-7)) for a,b in zip(g1,g2)]
    assert max(errors)<.00005 and torch.allclose(first,alt,rtol=1e-5,atol=1e-5)
    assert int(torch.count_nonzero(ctrl(rows)[:,0]))==0
    assert torch.allclose(losses(ctrl(rows)),(rows[:,16:]!=0).sum(1).float().log(),atol=1e-5)
    put(R/'seal.json',dict(lock=lock,forward=match,gradient=errors,initial_loss=float(expr.detach())))
    print('Checked',match,'steps',lock['steps'],'max gradient error',max(errors),flush=True)

def summarize(y):
    # An exact tie for the target shares each possible rank equally.
    higher=(y>y[:,:1]).sum(1)
    eq=(y==y[:,:1]).sum(1)
    hit=lambda n:(n-higher).clamp_min(0).minimum(eq).double()/eq
    return torch.stack((losses(y).double(),hit(1),hit(3)),1).sum(0)

@torch.no_grad()
def evaluate(net,ctrl,check):
    stats=[]
    for d in check:
        a=load(d)
        test=parity(net,a[:256])
        rows=torch.from_numpy(a).cuda()
        result={k:torch.zeros(3,device='cuda',dtype=torch.float64) for k in ['model','bias','uniform','float']}
        for z in rows.split(BATCH):
            y=net(z,True)
            n=(z[:,16:]!=0).sum(1).double()
            result['model']+=summarize(y)
            result['bias']+=summarize(ctrl(z))
            result['float']+=summarize(net(z,False))
            result['uniform']+=torch.stack([n.log(),1/n,(3/n).clamp(max=1)],1).sum(0)
        stats.append(dict(id=d['id'],rows=len(a),parity=test,values={k:(v/len(a)).tolist() for k,v in result.items()}))
    count=sum(x['rows'] for x in stats)
    mean={k:(sum(np.array(x['values'][k])*x['rows'] for x in stats)/count).tolist() for k in result}
    return dict(frames=stats,mean=mean,rows=count)

def run(resume):
    queue,check,lock=setup()
    assert lock==read(R/'seal.json')['lock']
    key=sha(R/'seal.json')
    path=R/'run'
    path.mkdir(exist_ok=resume)
    assert not (path/'result.json').exists()
    net,ctrl=init()
    opt=torch.optim.AdamW([dict(params=net.parameters(),weight_decay=.01),
                            dict(params=ctrl.parameters(),weight_decay=0.)],lr=.003)
    step=0
    logs=[]
    evaluations=[]
    started=time.monotonic()
    if resume:
        s=torch.load(path/'resume.pt',map_location='cpu',weights_only=True)
        assert s['key']==key
        net.load_state_dict(s['net'])
        ctrl.load_state_dict(s['ctrl'])
        opt.load_state_dict(s['opt'])
        step,logs,evaluations=s['step'],s['logs'],s['evaluations']
        assert step==sum((x['rows']+BATCH-1)//BATCH for x in queue[:len(logs)])
    def save():
        obj=dict(net=net.state_dict(),ctrl=ctrl.state_dict(),opt=opt.state_dict(),step=step,
                key=key,logs=logs,evaluations=evaluations)
        torch.save(obj,path/'resume.tmp')
        (path/'resume.tmp').replace(path/'resume.pt')
    start=len(logs)
    initial_step=step
    total=lock['steps']
    with ThreadPoolExecutor(1) as pool:
        if start<len(queue):future=pool.submit(load,queue[start])
        for i in range(start,len(queue)):
            if (R/'pause.request').exists():
                save()
                print('Paused before',i,flush=True)
                return
            rows=torch.from_numpy(future.result()).cuda()
            del future
            if i+1<len(queue):future=pool.submit(load,queue[i+1])
            n=len(rows)
            g=torch.Generator(device='cuda').manual_seed(SEED+100+i)
            perm=torch.randperm(n,device='cuda',generator=g)
            sums=torch.zeros(2,device='cuda',dtype=torch.float64)
            for ids in perm.split(BATCH):
                z=rows[ids]
                f=.01+.99*.5*(1+math.cos(math.pi*step/(total-1)))
                opt.param_groups[0]['lr']=.003*f
                opt.param_groups[1]['lr']=.012*f
                qat=step>=3*total//4
                opt.zero_grad(set_to_none=True)
                joint=torch.stack((losses(net(z,qat)).sum(),losses(ctrl(z)).sum()))
                (joint.sum()/BATCH).backward()
                opt.step()
                net.clip()
                sums+=joint.detach()
                step+=1
            score=(sums/n).tolist()
            assert np.isfinite(score).all()
            elapsed=time.monotonic()-started
            eta=(total-step)*elapsed/(step-initial_step)
            logs.append(dict(id=queue[i]['id'],step=step,rows=n,loss=score,rate=.003*f,qat=qat))
            del perm,z,rows
            put(path/'status.json',dict(completed=i+1,steps=step,total=total,seconds_left=eta,loss=score))
            if i==start or (i+1)%16==0:
                print(i+1,step,total,[round(x,6) for x in score],'seconds left',round(eta),flush=True)
            if (i+1)%92==0:
                ep=(i+1)//92
                arr=net.quantize()
                out=path/f'policy-{ep}.npz'
                np.savez(out,**arr)
                ctrl_out=path/f'bias-{ep}.npz'
                np.savez(ctrl_out,**{k:v.detach().cpu().numpy() for k,v in ctrl.named_parameters()})
                report=evaluate(net,ctrl,check)
                evaluations.append(dict(epoch=ep,model=sha(out),bias=sha(ctrl_out),check=report))
                print(ep,report['mean'],flush=True)
            save()
    assert len(evaluations)==EPOCHS and step==total and sum(x['rows'] for x in logs)==lock['training_rows']
    put(path/'result.json',dict(key=key,steps=step,evaluations=evaluations,logs=logs))
    print('Complete',step,sha(path/'result.json'),flush=True)

if __name__=='__main__':
    if sys.argv[1:]==['check']:preflight()
    else:
        assert sys.argv[1:] in (['start'],['resume'])
        run(sys.argv[1]=='resume')
