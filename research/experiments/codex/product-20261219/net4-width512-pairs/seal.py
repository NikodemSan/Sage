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
    old=ROOT.parent/'net4-width512'
    base=ROOT.parent/'net4-width512-pairs-cost'
    cost=read(base/'summary.json')
    assert cost['meetsCostGate'] and cost['parity']['legal']==23859
    for f in ('oracle.py','pairs/zboard.py','pairs/zeval.py'):
        assert sha(base/f)==read(base/'sha256.json')[f]==sha(ROOT/f.split('/')[-1])
    assert sha(old/'fast/run-4/epoch-4.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    assert read(ROOT/'cache-check.json')['shards']==288
    for f in ('check_data.py','sl_spec.py','audit.json','test.json','fast/blocks.json','fast/cache.py','fast/worker.py'):
        assert sha(ROOT/f)==sha(old/f)
    files=sorted(f.name for f in ROOT.iterdir() if f.suffix in ('.py','.cmd','.md','.json','.inc','.cu'))
    files+=['../net4-scale812/data/manifest.json','../net4-width512/fast/run-4/epoch-4.npz','../net4-width512-pairs-cost/summary.json']
    freeze(ROOT,files,**{k:pf[k] for k in ('device','torch','cuda')},width=512,epochs=4,extra_rows=1488,extra_channels=256)
    freeze(FAST,['blocks.json','worker.py','sparse.py','sparse.cu','cache.py'],parent=sha(ROOT/'ready.json'))
    print(sha(FAST/'ready.json'))
