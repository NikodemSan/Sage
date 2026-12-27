import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
"""Lock the preflight and all inputs to the single matched fit."""
from pathlib import Path
from adapt import B,T,R,BASE,FAST,EIGHT,NETWORK,EVIDENCE,read,sha,main as rebuild
import json
from pipeline import ROOT,FAST as F,RUN,STATE
PARENT_REPORT='283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242'

def freeze(base,names,**metadata):
    files={name:sha(base/name) for name in names}
    with (base/'ready.json').open('x') as f:json.dump(dict(files=files,**metadata),f,indent=2)

def main():
    assert __debug__ and R==ROOT and not STATE.exists() and not RUN.exists()
    rebuild()
    kernel=read(R/'kernel.json')
    assert kernel['kernel']==sha(R/'zdense.py') and kernel['script']==sha(R/'kernel_check.py')
    assert kernel['checked']==768 and kernel['parent']['exact']==837 and kernel['parent']['sha256']==EIGHT
    pf=read(R/'preflight.json')
    assert pf['steps']==0 and pf['predictions']==98304 and pf['changed']>16000
    assert pf['parity']['exact']==837 and pf['deltas']['compared']['legal']==23859
    assert pf['parity']['sha256']==pf['deltas']['weights']
    assert all(v<2e-5 for record in pf['comparisons'] for v in record['gradient_relative_error'].values())
    assert all(r['max_error_cp']<=.002 for r in pf['comparisons'])
    assert pf['deltas']['direct']['queries']==25541
    assert max(r['peak_mib'] for r in pf['timings'])<4096
    assert pf['scratch_init_loss']==read(B/'preflight.json')['scratch_init_loss']
    assert sha(B/'fast/run-4/verified.json')==PARENT_REPORT
    assert sha(R/'test.json')==read(R/'audit.json')['test'] and read(R/'audit.json')['train_val_overlap']==0
    ck=read(R/'cache-check.json')
    assert ck['shards']==288 and ck['positions']==811597824 and ck['blocks']==sha(F/'blocks.json')
    assert ck['manifest']==sha(R.parent/'net4-scale812/data/manifest.json')==read(R/'audit.json')['manifest']
    assert not (R/'ready.json').exists() and not (F/'ready.json').exists()
    files=sorted(f.name for f in R.iterdir() if f.suffix in ('.py','.md','.json') and f.name!='README.md')
    files+=['../net4-scale812/data/manifest.json','../net4-product1024/fast/run-4/epoch-4.npz',
            '../net4-product1024/fast/run-4/verified.json','../net4-product-dense/inputs.json',
            '../net4-product-dense/assessment.json','../net4-product-dense-fit/ready.json',
            '../net4-product-dense-fit/fast/ready.json','../net4-product-dense-fit/fast/run-4/epoch-4.npz',
            '../net4-product-dense-fit/fast/run-4/verified.json']
    freeze(R,files,**{k:pf[k] for k in ('device','torch','cuda')},width=1024,epochs=4,products_per_side=512,units=32,projection_rows=8)
    freeze(F,['blocks.json','worker.py','sparse.py','sparse.cu','cache.py'],parent=sha(R/'ready.json'))
    print(sha(F/'ready.json'))

if __name__=='__main__':main()
