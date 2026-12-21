"""Freeze verified local inputs only. No weight or game selection."""
from pipeline import ROOT,FAST,RUN,STATE,sha,read
import json
def freeze(base,names,**metadata):
    files={name:sha(base/name) for name in names}
    with (base/'ready.json').open('x') as f:json.dump(dict(files=files,**metadata),f,indent=2)
if __name__=='__main__':
    assert not STATE.exists() and not RUN.exists()
    pf=read(ROOT/'preflight.json')
    assert pf['steps']==0 and pf['exact_outputs']==98304 and pf['parity']['exact']==837
    assert pf['deltas']['compared']['legal']==23859
    assert pf['parity']['sha256']==pf['deltas']['weights']
    assert all(max(r['gradient_relative_error'])<5e-6 for r in pf['comparisons'])
    assert pf['deltas']['direct']['queries']==25541
    old=ROOT.parent/'net4-product1024'
    base=ROOT.parent/'net4-product1024-group-slice'
    cost=read(base/'summary.json')
    assert cost['meetsCostGate'] and cost['parity']['legal']==23859
    for f in ('oracle.py','product/zboard.py','product/zeval.py'):
        assert sha(base/f)==read(base/'sha256.json')[f]==sha(ROOT/f.split('/')[-1])
    assert sha(old/'fast/run-4/epoch-4.npz')=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
    assert read(ROOT/'cache-check.json')['shards']==288
    for f in ('check_data.py','sl_spec.py','audit.json','test.json','fast/blocks.json','fast/cache.py'):
        assert sha(ROOT/f)==sha(old/f)
    assert sha(old/'fast/run-4/verified.json')=='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'
    assert max(t['peak_mib'] for t in pf['timings'])<4096
    assert all(t['width']==1024 for t in pf['timings']) and len(pf['timings'])==4
    files=sorted(f.name for f in ROOT.iterdir() if f.suffix in ('.py','.cmd','.md','.json','.inc','.cu'))
    files+=['../net4-scale812/data/manifest.json','../net4-product1024/fast/run-4/epoch-4.npz','../net4-product1024-group-slice/summary.json']
    files.append('../net4-product1024/fast/run-4/verified.json')
    freeze(ROOT,files,**{k:pf[k] for k in ('device','torch','cuda')},width=1024,epochs=4,products_per_side=512,groups=16,group_width=32)
    freeze(FAST,['blocks.json','worker.py','sparse.py','sparse.cu','cache.py'],parent=sha(ROOT/'ready.json'))
    print(sha(FAST/'ready.json'))
