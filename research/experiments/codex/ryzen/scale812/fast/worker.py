"""Single-device worker. Original data, network and schedule, restart at a batch boundary."""
from pathlib import Path
import sys,time,math,traceback,threading,json,os
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent))
import train_cuda as t
import torch,numpy as np
from concurrent.futures import ThreadPoolExecutor
import sparse,cache
t.EPOCHS=int(os.environ['SAGE_SCALE_EPOCHS'])
assert t.EPOCHS in (1,4)
R=H/f'run-{t.EPOCHS}'
PAUSE=H.parent/'pause.request'
GROUP=516
def atomic(path,obj):
    for i in range(12):
        try:
            t.atomic(path,obj)
            return
        except PermissionError:time.sleep(.04)
    raise OSError(path)
def check_lock():
    parent=t.verify_ready()
    info=t.read(H/'ready.json')
    assert parent==info['parent']
    for f,h in info['files'].items():
        if t.sha(H/f)!=h:raise RuntimeError('Changed fast input '+f)
    return t.sha(H/'ready.json')+'-epochs-'+str(t.EPOCHS)
def restore(net,opt,path,key):
    state=torch.load(path,map_location='cpu',weights_only=True)
    assert state['lock']==key
    net.load_state_dict(state['model'])
    opt.load_state_dict(state['optimizer'])
    step=state['step']
    assert (state['epoch'],state['index'])==divmod(step//GROUP,96)
    return step,state['history']
def save(net,opt,step,key,history):
    ep,j=divmod(step//GROUP,96)
    t.checkpoint(net,opt,ep,j,step,key,history)
def apply_step(net,opt,d,rows,step,total):
    lr=.00002+.5*(.002-.00002)*(1+math.cos(math.pi*step/(total-1)))
    opt.param_groups[0]['lr']=lr
    net.qat=step>=3*total//4
    opt.zero_grad(set_to_none=True)
    loss=d.loss(net,rows)
    loss.backward()
    opt.step()
    net.clip()
    return loss.detach()
def permutation(group,count=GROUP*t.BATCH):
    gen=torch.Generator(device='cuda').manual_seed(t.SEED+group)
    return torch.randperm(count,device='cuda',generator=gen)
def read_group(recs,blocks,stop):
    data=np.empty((GROUP*t.BATCH,36),np.int16)
    off=0
    for r in recs:
        if stop.is_set() or PAUSE.exists():return None
        item=blocks[r['file']]
        assert item['source']==r['sha256']
        arr=cache.read(item)
        assert len(arr)==r['count']
        data[off:off+len(arr)]=arr
        off+=len(arr)
    assert off==len(data)
    return data

def train(resume):
    t.RUN=R
    status=t.hardware()
    key=check_lock()
    m=t.read(t.D/'manifest.json')
    blocks=t.read(H/'blocks.json')
    net=sparse.model_class(t.nc.SageNet,'fused')().cuda()
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    total=t.EPOCHS*(m['positions']//t.BATCH)
    assert total==49536*t.EPOCHS and m["positions"]==811597824 and t.BATCH==16384
    step,history=restore(net,opt,R/'resume.pt',key) if resume else (0,[])
    assert 0<=step<=total and len(history)==step//(96*GROUP)
    first=step
    def update(state):
        status.update(state=state,step=step,total=total,history=history,lock=key,updated=time.time())
        atomic(R/'status.json',status)
    def pause():
        if step>first and not math.isfinite(loss.item()):raise ArithmeticError('nonfinite loss')
        save(net,opt,step,key,history)
        update('paused')
        print('Paused at',step,flush=True)
    update('starting')
    if PAUSE.exists():return pause()
    d=sparse.FastInputs(t)
    v=torch.from_numpy(t.read_block(m['validation'])[:,4:].copy()).cuda()
    if step==0:
        assert t.validate(net,d,v)==t.read('check.json')['scratch_init_loss']
        save(net,opt,0,key,history)
    groups=[g for ep in range(t.EPOCHS) for g in t.groups(m['train'],ep)]
    assert len(groups)==96*t.EPOCHS
    start=step//GROUP
    clock=time.monotonic()
    if PAUSE.exists():return pause()
    stop=threading.Event()
    with ThreadPoolExecutor(1) as pool:
        try:
            if start<len(groups):future=pool.submit(read_group,groups[start],blocks,stop)
            for number in range(start,len(groups)):
                ep,j=divmod(number,96)
                while not future.done():
                    if PAUSE.exists():return pause()
                    time.sleep(.03)
                if future.result() is None or PAUSE.exists():return pause()
                batchset=torch.from_numpy(future.result()).cuda()
                del future
                if number+1<len(groups):future=pool.submit(read_group,groups[number+1],blocks,stop)
                perm=permutation(number)
                assert step//GROUP==number
                for offset in range(step%GROUP,GROUP):
                    if PAUSE.exists():return pause()
                    ids=perm[offset*t.BATCH:(offset+1)*t.BATCH]
                    loss=apply_step(net,opt,d,batchset[ids],step,total)
                    step+=1
                    if step==first+1 or step%64==0 or step%GROUP==0 or PAUSE.exists():
                        value=loss.item()
                        if not math.isfinite(value):raise ArithmeticError('nonfinite loss')
                        speed=(step-first)*t.BATCH/(time.monotonic()-clock)
                        status.update(epoch=ep+1,group=j+1,loss=value,lr=opt.param_groups[0]['lr'],qat=net.qat,
                            positions_per_second=speed,seconds_left=(total-step)*t.BATCH/speed)
                        update('running')
                        print(step,total,value,round(speed),flush=True)
                del batchset,perm
                if j==95:
                    history.append(t.validate(net,d,v))
                    t.export(net,ep+1,step,history,key)
                    update('validated')
                save(net,opt,step,key,history)
                if PAUSE.exists():
                    update('paused')
                    return
        finally:stop.set()
    assert step==total
    import parity
    status['engine_check']=parity.measure(R/f'epoch-{t.EPOCHS}.npz')
    update('complete')
if __name__=='__main__':
    if sys.argv[1:] not in (['start'],['resume']):raise SystemExit('Use the launcher.')
    import msvcrt
    with (R/'worker.lock').open('a+b') as f:
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:train(sys.argv[1]=='resume')
        except BaseException:
            traceback.print_exc()
            atomic(R/'status.json',dict(state='failed',updated=time.time()))
            raise
