"""Load the weights sagecheck.rs saved into our PyTorch trainer and compare the loss."""
import sys,numpy as np,torch
sys.path.insert(0,'trainer-checkout')
from trainer.train import config,build
from trainer.model import features,loss_rows
from trainer.data import read,REF
n=16384; x=read(REF/'sample_training_rows.i16'); x=x[torch.randint(len(x),(n,),generator=torch.Generator().manual_seed(1))].cuda()
m=build(config('hsh16d'),'cuda'); H=1024
for k in (10,300):
    r=lambda f,*s: torch.from_numpy(np.fromfile(f'work/w{k}-{f}.f32','<f4').copy()).view(*s).cuda()
    with torch.no_grad():
        m.A.copy_(r('a',6144,H)); m.shared.copy_(r('shared',768,H)); m.C.copy_(2*r('c',-1,512)); m.b.copy_(r('b',H))
        m.h.copy_(r('h_w',H,8).T); m.hb.copy_(r('h_b',8)); m.p.copy_(r('p_w',H,128).T.reshape(8,16,H)); m.o.copy_(r('p_b',8,16)); m.v.copy_(r('v',16,8).T)
        m.d.copy_(r('d_w',32,256).T.reshape(8,32,32)); m.db.copy_(r('d_b',8,32)); m.e.copy_(r('e',32,8).T); m.qat=False
        print('step',k,'loss %.9e'%loss_rows(m,x).mean().item())
