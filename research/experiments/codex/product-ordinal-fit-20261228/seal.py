"""Check training-only score gradient and the original data path. Reuse the locked parent's network arithmetic."""
from pathlib import Path
import sys
R=Path(__file__).resolve().parent
F=R/'fast'
sys.path[:0]=[str(R),str(F)]
from adapt import sha, read, put, CACHE, BLOCKS, MANIFEST, BASE
import threading
import worker as w
from worker import t, sparse, torch

def check():
    assert __debug__ and not w.R.exists() and not (R/'ready.json').exists()
    src=read(R/'sources.json')
    parent=R.parent/src['source']
    assert sha(parent/'ready.json')==src['parent'] and sha(parent/'fast/ready.json')==src['fast']
    for n,h in src['inputs'].items():
        assert sha(parent/n)==h
    assert t.D==CACHE and sha(t.D/'manifest.json')==MANIFEST and sha(F/'blocks.json')==BLOCKS
    info=t.hardware()
    assert info['torch']=='2.9.1+cu126' and t.EPOCHS==4 and w.GROUP==516
    m=read(t.D/'manifest.json')
    blocks=read(F/'blocks.json')
    assert len(blocks)==288 and sum(x['count'] for x in m['train'])==811597824 and t.BATCH==16384
    assert t.LAM==.95 and t.SCALE==.32 and t.SEED==151226
    for epoch in range(4):
        groups=t.groups(m['train'],epoch)
        names=[r['file'] for group in groups for r in group]
        assert len(groups)==96 and len(set(names))==len(names)==288 and set(names)==set(blocks)
        assert all(r['file'].startswith(str(j)+'-') for g in groups for j,r in enumerate(g))
    assert len(groups)*w.GROUP*4==198144
    net=sparse.model_class(t.nc.SageNet,'fused')(kb=8,hidden=1024).cuda()
    d=sparse.FastInputs(t)
    val=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    info['scratch_init_loss']=t.validate(net,d,val)
    assert info['scratch_init_loss']==src['validation_initial']
    first=t.groups(m['train'],0)[0]
    rows=w.read_group(first,blocks,threading.Event())
    ref=t.Inputs()
    import objective
    import csv
    cal=list(csv.DictReader((R/'calibration.tsv').read_text().splitlines(),delimiter='\t'))
    expected=[(float(r['win50_cp']),float(r['temperature_cp'])) for r in cal]
    assert expected==list(objective.CURVES)
    assert all(int(r['head'])==i for i,r in enumerate(cal))
    assert sha(R/'objective.py')==src['objective']
    tests=[]
    for j,r in enumerate(first):
        start=j*r['count']
        sub=torch.from_numpy(rows[start:start+t.BATCH]).cuda()
        a=ref.unpack(torch.nn.functional.pad(sub,(4,0)))
        b=d.unpack(sub)
        assert len(a)==len(b)==6 and all(torch.equal(x,y) for x,y in zip(a,b,strict=True))
        assert torch.equal(b[4],sub[:,32].float()*.32)
        assert torch.equal(b[5],(sub[:,35].long()>>8).float())
        assert torch.max(torch.abs(b[5]))<=1
        pred=net(*b[:4])
        h=objective.loss(pred,b[4],b[5],b[3])
        grad,=torch.autograd.grad(h,pred)
        # Check a separate analytic double-precision derivative in centipawn units.
        with torch.no_grad():
            logits=pred.double()
            s,r0=b[4].double(),b[5].double()
            param=torch.tensor(expected,dtype=torch.float64,device='cuda')[b[3]]
            midpoint,temp=param[:,0],param[:,1]
            signed=lambda z:torch.sigmoid((z-midpoint)/temp)-torch.sigmoid((-z-midpoint)/temp)
            u=torch.sigmoid(logits/400.)
            old=(u-(.95*torch.sigmoid(s/400.)+.025*(r0+1)))*u*(1-u)/200.
            direct=(signed(logits)-.95*signed(s)-.05*r0)/6400.
            reference=.75*direct+.25*old
            err=float((grad.double()*len(pred)-reference).abs().max().item())
            assert torch.isfinite(h).item() and torch.isfinite(grad).all().item()
            assert err<2e-10 and grad.abs().max()>0
        tests.append(dict(file=r['file'],n=t.BATCH,score_mean=float(b[4].mean().item()),
                          gradient_error=err,objective=float(h.detach().item())))
    info.update(steps=0,inputs=tests,manifest=MANIFEST,parent_preflight=src['inputs']['preflight.json'])
    put('preflight.json',info)
    names=sorted(f.name for f in R.iterdir() if f.suffix in ('.py','.json','.md'))
    names+=['calibration.tsv','../net4-scale812/data/manifest.json']
    names+=['../'+src['source']+'/fast/run-4/'+n for n in ('verified.json','epoch-4.npz')]
    put('ready.json',dict(files={n:sha(R/n) for n in names},device=info['device'],torch=info['torch'],
        cuda=info['cuda'],epochs=t.EPOCHS,width=1024,variant=src['variant'],steps=198144))
    put('fast/ready.json',dict(parent=sha(R/'ready.json'),files={
        n:sha(F/n) for n in ('blocks.json','worker.py','sparse.py','sparse.cu','cache.py')}))
    print('Sealed with no optimizer steps.',w.check_lock(),info)

if __name__=='__main__':
    check()
