"""Seal a launch only after all inputs, reference evaluations and CUDA probes pass."""
from pathlib import Path
import tempfile,json,time
import train_cuda as t
import numpy as np,torch
import parity
def main():
    m=t.read('data/manifest.json')
    a=t.read('audit.json')
    c=t.read('check.json')
    assert a['train']==m['positions']==202899456 and a['validation']==262144 and a['train_val_overlap']==0
    assert a['test_rows']==len(t.read('test.json')) and a['test']==t.sha('test.json')
    assert a['manifest']==t.sha('data/manifest.json')
    assert c['steps']==0 and c['batch']==t.BATCH and c['group']==516*t.BATCH
    assert m['builder']==t.sha('build.py') and m['src']==t.sha('thin.cpp') and m['decoder']==t.sha('thin.exe')
    assert t.sha('weights.npz')=='e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6'
    assert not t.RUN.exists()
    for epoch in range(t.EPOCHS):
        groups=t.groups(m['train'],epoch)
        assert len({r['sha256'] for g in groups for r in g})==72
        assert sum(r['count'] for g in groups for r in g)==m['positions']
    status=t.hardware()
    net=t.nc.SageNet().to('cuda')
    opt=torch.optim.Adam(net.parameters(),lr=.002)
    with tempfile.TemporaryDirectory(dir=t.ROOT) as tmp:
        t.RUN=Path(tmp)
        t.checkpoint(net,opt,0,0,0,'probe',[])
        obj=torch.load(t.RUN/'resume.pt',weights_only=True,map_location='cuda')
        assert obj['step']==0 and not obj['optimizer']['state']
        net.load_state_dict(obj['model'])
        opt.load_state_dict(obj['optimizer'])
        val=t.validate(net,t.Inputs(),torch.from_numpy(t.read_block(m['validation'])).to('cuda'))
        assert abs(val-c['scratch_init_loss'])<1e-5
        t.nc.load_npz_into(net,'weights.npz')
        t.export(net,0,0,[c['pin_val_loss']],'probe')
        z=dict(np.load(t.RUN/'epoch-0.npz'))
        old=dict(np.load('weights.npz'))
        for k in ('w1','w2','b1','b2','mg','eg'):assert np.array_equal(z[k],old[k])
    pin=parity.measure('weights.npz')
    assert pin['exact']==a['test_rows']
    t.atomic(Path('pin.json'),pin)
    files='train_cuda.py sl_spec.py zboard.py zeval.py nnue_common.py weights.npz parity.py launch.py data/manifest.json test.json audit.json pin.json check.json requirements.txt PLAN.md'.split()
    ready=dict(**status,files={f:t.sha(f) for f in files},positions=a['train'],val=a['validation'],test=a['test_rows'],steps=0)
    t.atomic(Path('ready.json'),ready)
    print(pin,t.verify_ready())
if __name__=='__main__':main()
