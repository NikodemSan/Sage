"""Seal the measured path. Never starts a worker or updates any weights."""
import worker as w
from worker import t,H
import control as c
import statistics
def main():
    assert not (H/'run').exists() and not (H.parent/'run').exists()
    status=t.hardware()
    parent=t.verify_ready()
    assert parent=='14e1554ee71e8d108a97e8b01d5e1e86d6c2b5fbbcf9e082e8663859001d7d31'
    blocks=t.read(H/'blocks.json')
    assert len(blocks)==72
    v=t.read(H/'verified.json')
    assert sum(a['length'] for a in blocks.values())==v['cache_bytes']
    assert len(v['records'])==4
    assert all(a['positions']==327680 and len(a['grad'])==6 and max(d['rel'] for g in a['grad'] for d in g)<5e-6 for a in v['records'])
    r=t.read(H/'compare.json')['records']
    assert len(r)==10
    assert all(p['mismatched']==p['loss_diff']==0 for p in r if p['method']=='fused')
    sm=t.read(H/'sandbox.json')
    assert [s['step'] for s in sm['pauses']]==[9,519]
    sim=t.read(H/'trajectory.json')['records']
    assert len(sim)==16 and max(abs(s['candidate']-s['reference']) for s in sim)<1e-5
    files='worker.py cache.py control.py sparse.py sparse.cu blocks.json ../Pause.cmd ../Resume.cmd ../Status.cmd'.split()
    evidence='compare.py compare.json verify.py verified.json time_ops.py time_ops.json trajectory.py trajectory.json sandbox.py sandbox.json tune.py tune.json profile_ops.py seal_fast.py'.split()
    key=dict(**status,parent=parent,files={f:t.sha(H/f) for f in files},evidence={f:t.sha(H/f) for f in evidence},steps=0)
    t.atomic(H/'ready.json',key)
    c.dry()
    print('Verified',w.check_lock())
if __name__=='__main__':main()
