"""Same Product training worker with a training-only piece-square factor. Windows."""
import os
from pathlib import Path
import sys
import time
import types
import traceback

ROOT=Path(__file__).resolve().parent
P=ROOT.parent/'net4-product1024'
OUT=ROOT/'fit'
PAUSE=ROOT/'pause.request'
os.environ['NUMBA_CACHE_DIR']=str(ROOT/'numba-cache')
sys.path[:0]=[str(P/'fast'),str(P)]
try:
    import worker as w
    from worker import torch,t,sparse
finally:
    os.chdir(ROOT)

assert Path(w.__file__)==P/'fast/worker.py' and Path(t.__file__)==P/'train_cuda.py'
assert Path(t.nc.__file__)==P/'nnue_common.py' and Path(sparse.__file__)==P/'fast/sparse.py'
PARENT='0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579-epochs-4'
INCUMBENT='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
INITIAL=.007077254820615053
LAST=.002086855238303542
def check():
    wd=Path.cwd()
    try:
        os.chdir(P)
        assert w.check_lock()==PARENT
        assert t.sha('fast/run-4/verified.json')=='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
        assert t.sha('fast/run-4/epoch-4.npz')==INCUMBENT
        assert t.read('preflight.json')['scratch_init_loss']==INITIAL
        assert t.read('fast/run-4/verified.json')['history'][-1]==LAST
        assert (t.BATCH,t.SEED,t.LAM,t.SCALE,t.EPOCHS,w.GROUP)==(16384,151226,.95,.32,4,516)
        return {n:t.sha(ROOT/n) for n in ['shared.py','check.py','PLAN.md']}
    finally:
        os.chdir(wd)


class Shared(t.nc.SageNet):
    def __init__(self,kb=8,hidden=1024):
        super().__init__(kb,hidden)
        self.common=torch.nn.Parameter(torch.zeros(768,1024))
        mask=torch.ones(768,1)
        mask[5*64:6*64]=0
        self.register_buffer('mask',mask,persistent=False)

    def effective(self):
        return (self.w1.view(8,768,1024)+self.mask*self.common).view_as(self.w1)

    def forward(self,first,second,baseline,bucket):
        u,b,v,h=self.effective(),self.b1,self.w2,self.b2
        if self.qat:
            qa,qb=t.nc.QA,t.nc.QB
            u,b,v,h=[self._ste(a,s) for a,s in [(u,qa),(b,qa),(v,qb),(h,qb)]]
        acc=sparse.Sparse.apply(torch.cat([first,second]),u)
        return baseline+t.nc.CP_SCALE*(sparse.Head.apply(acc,b,v,bucket)+h[bucket])

    @torch.no_grad()
    def clip(self):
        c=self.mask*self.common
        self.w1.view(8,768,1024).clamp_(min=-3.-c,max=3.-c)
        self.b1.clamp_(-3.,3.)
        self.w2.clamp_(-7.9,7.9)
        self.b2.clamp_(-7.9,7.9)

    @torch.no_grad()
    def fold(self,cls=t.nc.SageNet,device='cpu'):
        with torch.random.fork_rng(devices=[]):
            x=cls(kb=8,hidden=1024).to(device)
        x.w1.copy_(self.effective())
        for name in ('b1','w2','b2'):
            getattr(x,name).copy_(getattr(self,name))
        x.qat=self.qat
        return x


def run(resume):
    pre=t.read(ROOT/'checks.json')
    assert pre['parent']==PARENT and pre['checks_passed'] is True and pre['inputs']==check()
    key='product-shared-'+t.sha(ROOT/'checks.json')
    assert not (OUT/'status.json').exists() or resume
    if resume:
        assert (OUT/'resume.pt').exists() and t.read(OUT/'status.json')['state']!='complete'
    w.R=OUT
    t.RUN=OUT
    w.PAUSE=PAUSE
    assert w.R.parent==w.PAUSE.parent==ROOT and ROOT!=P
    # The parent worker expects preflight.json and parity.py's test.json in P.
    # All writes go to the absolute OUT. Override factories in this process only.
    orig_export=t.export
    def select(base,method):
        assert base is t.nc.SageNet and method=='fused'
        return Shared
    def export(net,epoch,step,history,lock):
        x=net.fold()
        assert torch.isfinite(x.w1).all() and x.w1.abs().max()<3.00001
        assert not net.common[320:384].count_nonzero().item()
        orig_export(x,epoch,step,history,lock)
        w.atomic(OUT/f'fold-{epoch}.json',dict(sha256=t.sha(OUT/f'epoch-{epoch}.npz'),
            common_rms=float(net.common.detach().square().mean().sqrt()),
            residual_rms=float(net.w1.detach().square().mean().sqrt()),
            folded_rms=float(x.w1.detach().square().mean().sqrt()),loss=history[-1],
            steps=step,qat=net.qat,lock=lock))
    w.sparse=types.SimpleNamespace(model_class=select,FastInputs=sparse.FastInputs)
    w.check_lock=lambda:key
    t.export=export
    try:
        os.chdir(P)
        w.train(resume)
    finally:
        os.chdir(ROOT)


if __name__=='__main__':
    import msvcrt
    assert sys.argv[1:] in (['start'],['resume'])
    OUT.mkdir(exist_ok=True)
    with (OUT/'worker.lock').open('a+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        try:
            run(sys.argv[1]=='resume')
        except BaseException:
            traceback.print_exc()
            w.atomic(OUT/'error.json',dict(failed=time.time()))
            raise
