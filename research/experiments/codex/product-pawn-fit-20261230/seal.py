"""Pin source, clocks, training rows and checks before the single learning run."""
from pathlib import Path
import sys,json,hashlib
R=Path(__file__).resolve().parent
F=R/'fast'
C=R.parent/'net4-product-pawn-direct'
P=R.parent/'net4-product1024'

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def write(base,d):
    with (base/'ready.json').open('x',encoding='utf-8',newline='\n') as f:
        json.dump(d,f,indent=2,sort_keys=True)
        f.write('\n')

def check():
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert not (F/'run-4').exists() and not (R/'ready.json').exists() and not (F/'ready.json').exists()
    rec=read(C/'report-contact.json')
    assert rec['lock']==sha(C/'inputs.json') and rec['selected']
    for name,h in rec['proof'].items():assert sha(C/name)==h
    assert min(rec['summary'][k] for k in ['paired_speed','cpu_speed'])>=.93
    assert read(C/'inputs.json')['arm']=='trial'
    for k in ('zeval.py','zboard.py','zpaired.py'):
        assert sha(R/k)==read(C/'inputs.json')['engines']['contact'][k]
    assert sha(P/'ready.json')=='d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08'
    for home,names in [(Path('.'),['sl_spec.py','audit.json','cache-check.json','test.json']),
                       (Path('fast'),['cache.py','blocks.json'])]:
        cfg=read(P/home/'ready.json')
        assert all(sha(R/home/n)==cfg['files'][n] for n in names)
    ok=read(R/'audit.json')
    assert ok['manifest']==sha(R.parent/'net4-scale812/data/manifest.json')=='da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'
    assert ok['train_val_overlap']==0 and ok['test']==sha(R/'test.json')
    assert read(R/'cache-check.json')['shards']==288
    return rec

if __name__=='__main__':
    check()
    if sys.argv[1:]==['check']:
        print('Inputs match the pinned price and training data.')
        sys.exit(0)
    assert not sys.argv[1:]
    p=read(R/'preflight.json')
    assert p['steps']==0 and p['checked_rows']==18432 and p['exact_outputs']==65536
    assert all(len(x['gradient_relative_error'])==5 and max(x['gradient_relative_error'])<8e-6 for x in p['comparisons'])
    assert p['parity']['exact']==837 and p['parity']['sha256']==p['deltas']['weights']
    assert p['deltas']['compared']['legal']==23859
    files=[f.name for f in R.iterdir() if f.suffix in ('.py','.md','.json')]
    files+=['../net4-scale812/data/manifest.json','../net4-product-pawn-direct/inputs.json',
            '../net4-product-pawn-direct/report-contact.json']
    write(R,dict(files={n:sha(R/n) for n in files},torch=p['torch'],device=p['device'],cuda=p['cuda'],
            active=1024,train_rows=7680,folded_rows=18432,epochs=4,scale=.5))
    write(F,dict(files={n:sha(F/n) for n in ['sparse.py','sparse.cu','worker.py','cache.py','blocks.json']},parent=sha(R/'ready.json')))
    print(sha(F/'ready.json'))
