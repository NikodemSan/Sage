"""Read-only restore check. Runs in the training interpreter after a clean stop."""
from pathlib import Path
import hashlib, sys, os, json, math, zipfile
S=Path(__file__).resolve().parent
P=S.parent/'net4-product2048'
F=P/'fast'
R=F/'run-4'
os.chdir(P)
sys.path[:0]=[str(P),str(F)]
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as fh:return hashlib.file_digest(fh,'sha256').hexdigest()
def main():
    assert __debug__
    p=read(P/'pipeline.json');s=read(R/'status.json')
    assert p['state']==s['state']=='paused' and p['step']==s['step']
    assert (P/'pause.request').exists() and not (R/'resume.tmp').exists()
    import pipeline,worker
    key=pipeline.check()
    assert worker.check_lock()==s['lock']==key
    path=R/'resume.pt'
    h=sha(path)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None
    torch=worker.torch
    torch.set_num_threads(1)
    model=worker.sparse.model_class(worker.t.nc.SageNet,'fused')(kb=8,hidden=2048)
    opt=torch.optim.Adam(model.parameters(),lr=.002)
    step,history=worker.restore(model,opt,path,key)
    assert 0<step==s['step']<s['total']==198144
    assert history==s['history'] and len(history)==step//49536 and all(math.isfinite(x) for x in history)
    assert len(list(model.parameters()))==len(opt.state)==4
    for param in model.parameters():
        assert torch.isfinite(param).all()
        state=opt.state[param]
        assert state['step'].item()==step
        for field in ('exp_avg','exp_avg_sq'):
            x=state[field]
            assert x.shape==param.shape and torch.isfinite(x).all()
        assert (state['exp_avg_sq']>=0).all()
    assert h==sha(path)
    data=dict(step=step,total=s['total'],history=history,remaining=s['total']-step,
        step_group=step//worker.GROUP,step_offset=step%worker.GROUP,
        model_and_adam_restored=True,finite=True,checkpoint_sha256=h,recipe=key,
        status=sha(R/'status.json'),script=sha(Path(__file__)),exports={})
    for k in range(1,1+len(history)):
        ep=R/f'epoch-{k}.npz'
        with zipfile.ZipFile(ep) as z:assert z.testzip() is None
        data['exports'][ep.name]=sha(ep)
    out=S/f'pause-checked-{step}.json'
    if out.exists() and read(out)['script']!=data['script']:
        prior=read(out)
        assert dict(prior,script=data['script'])==data
        out=S/f'pause-checked-{step}-{data["script"][:12]}.json'
    if out.exists():assert read(out)==data
    else:
        with out.open('x',encoding='utf-8',newline='\n') as f:json.dump(data,f,indent=2,sort_keys=True)
    print('Resume validated',step,'of',s['total'],'history',history,flush=True)
    print('SHA256',h,'remaining minutes at recent pace',round(data['remaining']*16384/s['positions_per_second']/60,1))
if __name__=='__main__':main()
