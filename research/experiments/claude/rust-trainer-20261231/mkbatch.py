"""Real positions -> the Rust benchmark's batch file, with our own feature code."""
import sys,struct,numpy as np,torch
sys.path.insert(0,'trainer-checkout')
from trainer.model import features,target,NONE
from trainer.data import read,REF
from engine.sl_spec import CP_SCALE
for n in map(int,sys.argv[1:]):
    x=read(REF/'sample_training_rows.i16'); x=x[torch.randint(len(x),(n,),generator=torch.Generator().manual_seed(1))].cuda()
    us,th,base,bk=features(x,'fifteen')
    def split(t):
        t=t.view(n,32,2).cpu().numpy(); pl=np.where(t[:,:,0]>=NONE,-1,t[:,:,0]).astype('<i4'); s=np.where(t[:,:,1]>=NONE,-1,t[:,:,1]-6144).astype('<i4')
        o=np.argsort(s<0,axis=1,kind='stable'); s=np.take_along_axis(s,o,1); return pl,s
    a,b=split(us); c,d=split(th)
    B={'stm/pl':(2,a),'stm/st':(2,b),'ntm/pl':(2,c),'ntm/st':(2,d),'buckets':(2,bk.cpu().numpy().astype('<i4')),'base':(0,(base/400).cpu().numpy().astype('<f4')),'targets':(0,target(x).cpu().numpy().astype('<f4'))}
    with open(f'work/sage-{n}.batch','wb') as f:
        f.write(struct.pack('<Q',len(B)))
        for k in sorted(B):
            t,v=B[k]; v=v.ravel(); f.write(struct.pack('<Q',len(k))+k.encode()+bytes([t])+struct.pack('<Q',v.size)+v.tobytes())
    print(n,'pieces/side %.1f states/side %.1f'%((a>=0).sum()/n,(b>=0).sum()/n),len(x))
