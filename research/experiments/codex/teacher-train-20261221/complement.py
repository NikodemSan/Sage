"""Trace a preflight mismatch without taking an optimizer step."""
from trainer import *
import torch.nn.functional as F

def compare(net,d,arm):
    x=fixture(arm)
    keep=torch.arange(REPLAY,device='cuda')%257!=0
    mask=torch.cat([torch.ones_like(keep),keep])
    z=d.unpack(x)
    s=torch.cat([x[:REPLAY,32].float()*SCALE[arm],z[4][REPLAY:]])
    with torch.no_grad():
        logit=net(*z[:4])
    y=logit.detach().requires_grad_(True)
    lam=torch.full_like(s,t.LAM)
    p=torch.sigmoid(s/400)
    q=torch.sigmoid(y/400)
    v=z[5]
    r1=t.LAM*p+(1-t.LAM)*(v+1)*.5
    r2=lam*p+(1-lam)*(v+1)*.5
    ref=t.nc.loss_fn(y[mask],s[mask],v[mask],torch.zeros_like(s[mask]),t.LAM)*mask.float().mean()
    def grad(w):
        # Mathematical gradient of the output bias before its FP32 scatter.
        dy=torch.autograd.grad(w,y,retain_graph=True)[0]
        return np.bincount(z[3].cpu().numpy(),weights=dy.detach().cpu().numpy().astype('f8')*400,minlength=8)
    def loss(r):
        return ((q-r).square()*mask).mean()
    b=grad(ref)
    old=grad(loss(r1))
    new=grad(loss(r2))
    rho=lambda a:float(np.linalg.norm(b-a)/np.linalg.norm(b))
    return dict(target_changes=int(torch.count_nonzero(r1!=r2)),max_delta=float((r1-r2).abs().max()),
                original_bias_error=rho(old),corrected_bias_error=rho(new),reference_bias=b.tolist(),
                original_bias=old.tolist(),corrected_bias=new.tolist())


if __name__=='__main__':
    env=runtime()
    net,opt,_=q.model()
    d=q.sparse.FastInputs(t)
    out={arm:compare(net,d,arm) for arm in ARMS}
    put(R/'complement.json',dict(environment=env,checks=out,
        failed_preflight=dict(trainer='84343218d9a6847f5be24070591dd9dc01797995e35af6d6dcbbf8b2fa433e7b',
        gradient_relative_error=[3.8657574918943283e-07,3.5187753155696555e-07,8.665378459227213e-07,
                                 1.0561387171037495e-05],max_allowed=5e-6,optimizer_steps=0)))
    for n,x in out.items():
        print(n,x['target_changes'],x['original_bias_error'],x['corrected_bias_error'])
