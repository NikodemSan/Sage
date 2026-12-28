"""Offline Net 4 compatible training. 'check' never steps an optimizer or writes model weights."""
import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
for name in ('OMP_NUM_THREADS','NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import torch, numpy as np, hashlib,json,random,math,time,traceback
import nnue_common as nc
import sl_spec
from concurrent.futures import ThreadPoolExecutor
D=ROOT.parent/'net4-product-t80-data'
RUN=ROOT/'run'
SEED=151226
BATCH=16384
EPOCHS=4
LAM=.95
SCALE=.32
def sha(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def atomic(path,payload):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(payload,indent=2,allow_nan=False))
    tmp.replace(path)
def verify_ready():
    lock=read('ready.json')
    for f,h in lock['files'].items():
        if sha(f)!=h:raise ValueError('Changed since preflight: '+f)
    assert lock['torch']==torch.__version__ and lock['device']==torch.cuda.get_device_name()
    audit=read('audit.json')
    assert audit['manifest']==sha(D/'manifest.json') and audit['test']==sha('test.json')
    assert audit['train_val_overlap']==0
    return sha('ready.json')
def read_block(record):
    assert record==read(D/'manifest.json')['validation']
    x=np.fromfile(ROOT.parent/'net4-scale812/data'/record['file'],dtype='<i2').reshape(-1,40)
    assert len(x)==record['count'] and hashlib.sha256(x).hexdigest()==record['sha256']
    return x
def groups(train,epoch):
    rng=random.Random(SEED+epoch)
    streams=[[r for r in train if r['file'].startswith(str(k)+'-')] for k in range(3)]
    assert list(map(len,streams))==[96,96,96]
    for stream in streams:rng.shuffle(stream)
    return list(zip(*streams))
def read_group(records):
    return np.concatenate([read_block(r) for r in records])
class Inputs:
    def __init__(self):
        self.lookup=nc.Tables('cuda')
        self.mg=torch.as_tensor(nc.MG,device='cuda',dtype=torch.long)
        self.eg=torch.as_tensor(nc.EG,device='cuda',dtype=torch.long)
        self.ph=torch.as_tensor(nc.PHASE,device='cuda',dtype=torch.long)
    def unpack(self,x):
        p=x[:,4:36].long()
        kings=x[:,38].long()
        side=x[:,39].long()
        stm=side&255
        result=(side>>8).float()
        first,second=nc.make_features(self.lookup,p,stm,torch.stack((kings&255,kings>>8),1))
        phase=self.ph[p>>6].sum(1).clamp_max(24)
        base=(self.mg[p].sum(1)*phase+self.eg[p].sum(1)*(24-phase))//24
        base=torch.where(stm==0,base,-base).float()
        bucket=(((p!=768).sum(1)-2)//4).clamp(0,7)
        sc=x[:,36].float()*SCALE
        return first,second,base,bucket,sc,result
    def loss(self,model,x):
        a,b,base,bk,sc,r=self.unpack(x)
        pred=model(a,b,base,bk)
        return nc.loss_fn(pred,sc,r,torch.zeros_like(sc),LAM)
@torch.no_grad()
def validate(net,d,v):
    net.eval()
    score=torch.stack([d.loss(net,x) for x in v.split(BATCH)]).mean().item()
    net.train()
    assert math.isfinite(score)
    return score
def hardware():
    assert torch.cuda.is_available()
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    dev=torch.cuda.get_device_name()
    assert torch.cuda.mem_get_info()[0]>2*2**30, 'Insufficient GPU headroom'
    return dict(device=dev,torch=str(torch.__version__),cuda=torch.version.cuda)
def checkpoint(net,opt,epoch,index,step,lock,history):
    tmp=RUN/'resume.tmp'
    torch.save(dict(model=net.state_dict(),optimizer=opt.state_dict(),epoch=epoch,index=index,
                    step=step,lock=lock,history=history),tmp)
    tmp.replace(RUN/'resume.pt')
def export(net,epoch,step,history,lock):
    path=RUN/f'epoch-{epoch}.npz'
    tmp=RUN/'partial.npz'
    bound=nc.export_npz(net,tmp,dict(epoch=epoch,steps=step,recipe=lock,loss=history[-1],lam=LAM,score_factor=SCALE,
                                    seed=SEED,batch=BATCH,initialization='random',dataset='official-stockfish/master-binpacks',
                                    mix_manifest=sha(D/'manifest.json'),fresh_per_epoch=270532608))
    with np.load(tmp,allow_pickle=False) as z:
        assert bound<32767 and z['w1'].shape==(6145,1024) and z['w2'].shape==(8200,)
        w=z['w1'].astype(np.int64)
        assert int(np.max(np.abs(w[-1])+32*np.max(abs(w[:-1]),axis=0)))<32767
        assert np.array_equal(z['b1'],w[-1])
    tmp.replace(path)
    print('export',path.name,sha(path),flush=True)
