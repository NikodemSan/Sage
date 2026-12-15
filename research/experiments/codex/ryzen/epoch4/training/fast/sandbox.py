"""Disposable pause/resume and performance trial with invented non-chess inputs. Never touches experiment run."""
from pathlib import Path
import sys,time,json,tempfile
H=Path(__file__).resolve().parent
def child(tmp,resume):
    import worker as w
    import numpy as np,torch
    R=tmp/'run'
    assert tmp.parent==H and tmp.name.startswith('smoke-') and R!=w.R
    w.R=R
    w.PAUSE=R/'pause.request'
    w.check_lock=lambda:'synthetic'
    # Fake indices for unbiased timing, with variable pad count and synthetic labels.
    rng=np.random.default_rng(412)
    base=rng.integers(0,768,(65536,36),dtype=np.int16)
    base[:,:32][np.arange(32)[None,:]>=rng.integers(5,26,(len(base),1))]=768
    base[:,32]=rng.integers(-1500,1501,len(base))
    base[:,34]=rng.integers(0,64,len(base))+rng.integers(0,64,len(base))*256
    base[:,35]=rng.integers(0,2,len(base))+rng.integers(-1,2,len(base))*256
    w.read_group=lambda recs,blocks,stop:np.tile(base,(129,1))
    orig=w.apply_step
    count=0
    start=0
    samples=[]
    def wrapper(net,opt,d,rows,step,total):
        nonlocal count,start
        if count==0:
            assert step==(9 if resume else 0)
            if resume:
                prev=torch.load(R/'resume.pt',weights_only=True,map_location='cpu')
                for name,p in net.named_parameters():
                    assert torch.equal(p.cpu(),prev['model'][name])
                for k,s in opt.state_dict()['state'].items():
                    assert int(s['step'])==9
                    for name,v in s.items():assert torch.equal(v.cpu(),prev['optimizer']['state'][k][name])
            torch.cuda.reset_peak_memory_stats()
        # Verify actual resumed batch sequence, including the wrap into group two.
        if count in (0,1,2,507,508):
            n=step%w.GROUP
            ids=w.permutation(step//w.GROUP)[n*w.t.BATCH:(n+1)*w.t.BATCH].cpu().numpy()
            assert np.array_equal(rows.cpu().numpy(),base[ids%len(base)])
        if count in (32,160,288):
            torch.cuda.synchronize()
            start=time.perf_counter()
        loss=orig(net,opt,d,rows,step,total)
        count+=1
        if count in (160,288,416):
            torch.cuda.synchronize()
            samples.append((time.perf_counter()-start)*1000/128)
        if (not resume and count==9) or (resume and count==510):
            (tmp/'notify').touch()
            deadline=time.monotonic()+30
            while not w.PAUSE.exists():
                if time.monotonic()>deadline:raise TimeoutError()
                time.sleep(.01)
            (tmp/'notify').unlink()
            if resume:(tmp/'times.json').write_text(json.dumps(dict(ms=samples,peakMiB=torch.cuda.max_memory_allocated()/2**20)))
        assert count<=510
        return loss
    w.apply_step=wrapper
    w.train(resume)
def main():
    import control as c
    with tempfile.TemporaryDirectory(dir=H,prefix='smoke-') as tmp:
        tmp=Path(tmp)
        c.H=tmp
        c.R=tmp/'run'
        c.PAUSE=c.R/'pause.request'
        c.dry=lambda:None
        (tmp/'worker.py').write_text('import sys,pathlib\nsys.path.insert(0,'+repr(str(H))+')\nimport sandbox\nsandbox.child(pathlib.Path(__file__).parent,sys.argv[1]=="resume")\n')
        rec=[]
        for resume,expected in [(False,9),(True,519)]:
            c.launch(resume)
            deadline=time.monotonic()+100
            while not (tmp/'notify').exists():
                if not c.running() or time.monotonic()>deadline:raise RuntimeError((c.R/'training.log').read_text())
                time.sleep(.05)
            start=time.monotonic()
            c.request()
            elapsed=time.monotonic()-start
            s=c.status()
            assert s['state']=='paused' and s['step']==expected and not c.running()
            rec.append(dict(step=s['step'],elapsed=elapsed))
        result=dict(pauses=rec,**c.read(tmp/'times.json'))
        (H/'sandbox.json').write_text(json.dumps(result,indent=2))
        print(result)
if __name__=='__main__':main()
