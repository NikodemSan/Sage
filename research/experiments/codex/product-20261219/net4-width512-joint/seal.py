"""Freeze the training inputs after offline verification and before the first run."""
from pipeline import ROOT,FAST,RUN,STATE,sha,read
import json
def freeze(base,names,**metadata):
    files={name:sha(base/name) for name in names}
    with (base/'ready.json').open('x') as f:json.dump(dict(files=files,**metadata),f,indent=2)
if __name__=='__main__':
    assert not STATE.exists() and not RUN.exists()
    pf=read(ROOT/'preflight.json')
    assert pf['steps']==0 and pf['checked_outputs']==98304 and pf['parity']['exact']==837
    assert pf['agent']['sha']==pf['parity']['sha256'] and pf['agent']['seconds']<30
    assert pf['deltas']['compared']['legal']==23859
    assert pf['parity']['sha256']==pf['deltas']['weights']
    assert all(max(r['gradient_relative_error'])<2e-5 and r['max_cp']<.0005 for r in pf['comparisons'])
    old=ROOT.parent/'net4-scale812'
    assert sha(old/'ready.json')=='8208b7fdcc06b12df986f75a2ae036e1ba1fa8516680c82f897999d940b63b23'
    for f in ['sl_spec.py','zboard.py','audit.json','test.json','fast/blocks.json']:
        assert sha(ROOT/f)==read(old/'ready.json')['files'][f]
    assert sha(old/'fast/run-4/epoch-4.npz')=='9e1c1eb0c2ecd174b3b38571e4be5d815ce6d707798af309b3e3913533beedc4'
    assert sha(ROOT.parent/'net4-data-rebuild/fast/run/epoch-4.npz')=='e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194'
    files=sorted(f.name for f in ROOT.iterdir() if f.suffix in ('.py','.cmd','.md','.json'))
    files+=['../net4-scale812/data/manifest.json','../net4-scale812/fast/run-4/epoch-4.npz','../net4-data-rebuild/fast/run/epoch-4.npz']
    assert sha(ROOT/'timing/pin/weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
    assert sha(ROOT/'timing/tail/zeval.py')==sha(ROOT/'zeval.py')
    files+=['timing/pin/weights.npz']+['timing/tail/'+p.name for p in sorted((ROOT/'timing/tail').glob('*.py'))]
    assert pf['parity']['joint_changed_cp']>0
    freeze(ROOT,files,**{k:pf[k] for k in ('device','torch','cuda')},width=512,joint=3,epochs=4)
    freeze(FAST,['blocks.json','worker.py','sparse.py','sparse.cu','cache.py'],parent=sha(ROOT/'ready.json'))
    print(sha(FAST/'ready.json'))
