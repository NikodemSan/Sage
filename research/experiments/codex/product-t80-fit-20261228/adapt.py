"""Make an isolated student using the incumbent architecture and a new data manifest."""
from pathlib import Path
import hashlib
import json
import sys

assert __debug__ and sys.version_info[:3]==(3,12,10)
R=Path(__file__).resolve().parent
D=R.parent
CACHE=D/'net4-product-t80-data'
BASE=D/'net4-scale812'
SOURCES={
    't13':('net4-product1024','product1024','d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08',
           '0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'),
    'walsh':('net4-product-walsh-fit','walsh32','36d823947e9548f37e35773ce23eeb1b35c59aa358b6d54cbbca4c24031b3a86',
             '517058c6bc735138c9248c902515c29866f4e96445214e862d8bfa8e748fa85d')}
MANIFEST='62b50457ff180cc7c79c65bb672b62183d8e9b7327119c813e0a85f441d6b9ec'
MIX='5230b71d3678e7fe3c67e279aff51e4d4a667a433ee7fb3ea2d289a384237f57'

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def save(n,b):
    path=R/n
    path.parent.mkdir(exist_ok=True)
    if isinstance(b,str):
        b=b.encode()
    if n.endswith('.py'):
        compile(b,n,'exec')
    if path.exists():
        assert path.read_bytes()==b,n
    else:
        with path.open('xb') as f:
            f.write(b)

def put(n,v):
    save(n,json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n')

def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def between(s,a,b,ins):
    i=s.index(a)
    return s[:i]+ins+s[s.index(b,i):]

def path_setup(s):
    if 'sys.path.insert(0,str(Path(__file__).resolve().parent))' in s:
        return s
    return 'import sys\nfrom pathlib import Path\nsys.path.insert(0,str(Path(__file__).resolve().parent))\n'+s

def build(variant):
    name,tag,parent,fast=SOURCES[variant]
    P=D/name
    assert sha(P/'ready.json')==parent and sha(P/'fast/ready.json')==fast
    assert read(P/'fast/ready.json')['parent']==parent
    original=read(P/'ready.json')['files']
    original.update({'fast/'+k:v for k,v in read(P/'fast/ready.json')['files'].items()})
    inputs={}
    def get(n):
        f=P/n
        assert sha(f)==original[n]
        inputs[n]=original[n]
        return f.read_bytes()
    text=lambda n:get(n).decode().replace('\r\n','\n')
    ref=P/'fast/run-4/epoch-4.npz'
    weight=sha(ref)
    verified=read(ref.parent/'verified.json')
    assert verified['exports'][ref.name]==verified['scores'][tag]['sha256']==weight
    assert verified['steps']==198144
    if variant=='t13':
        assert weight=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
    base_pf=json.loads(get('preflight.json'))
    assert base_pf['steps']==0 and base_pf['deltas']['compared']['legal']==23859
    for n in ('nnue_common.py','oracle.py','sl_spec.py','parity.py','test.json','zboard.py','zeval.py',
              'fast/sparse.py','fast/sparse.cu'):
        save(n,get(n))
    if variant=='walsh':
        for n in ('dense_train.py','zdense.py','zpaired.py'):
            save(n,get(n))
    save('deltas.py',path_setup(text('deltas.py')))
    s=text('fast/worker.py')
    if 'sys.path.insert(0,str(H))' not in s:
        s=replace(s,'sys.path.insert(0,str(H.parent))','sys.path.insert(0,str(H))\nsys.path.insert(0,str(H.parent))')
    save('fast/worker.py',s.replace('Original data, network','Mixed data, original network'))
    s=text('train_cuda.py')
    s=replace(s,"D=ROOT.parent/'net4-scale812/data'","D=ROOT.parent/'net4-product-t80-data'")
    s=replace(s,"x=np.fromfile(D/record['file']", """assert record==read(D/'manifest.json')['validation']
    x=np.fromfile(ROOT.parent/'net4-scale812/data'/record['file']""")
    s=replace(s,"dataset='official-stockfish/master-binpacks'","dataset='official-stockfish/master-binpacks',\n                                    mix_manifest=sha(D/'manifest.json'),fresh_per_epoch=270532608")
    save('train_cuda.py',s)
    s=text('fast/cache.py').split('def create(rec):')[0]
    s=replace(s,"data=(H.parents[1]/'net4-scale812/fast/blocks'/rec['file']).read_bytes()",
        """folder='net4-product-t80-data/private/blocks' if rec['file'].startswith('t80-') else 'net4-scale812/fast/blocks'
    data=(H.parents[1]/folder/rec['file']).read_bytes()""")
    save('fast/cache.py',s.rstrip()+'\n')
    s=path_setup(text('pipeline.py'))
    s=replace(s,"assert (directory/row['file']).stat().st_size==row['length']",
        """source=ROOT.parent/'net4-product-t80-data/private/blocks' if row['file'].startswith('t80-') else directory
        assert (source/row['file']).stat().st_size==row['length']""")
    s=between(s,"        assert set(audit['scores'])==","        assert all(x['exact']==837", """        assert set(audit['scores'])=={'incumbent','mixed'}
        assert delta['direct']['queries']==25541
""")
    save('pipeline.py',s)
    s=path_setup(text('assess.py'))
    s=between(s,"ref=R.parent/","for tag,p in arms.items():",f"""ref=R.parent/'{name}/fast/run-4/epoch-4.npz'
assert t.sha(ref)=='{weight}' and epochs==4
assert t.sha(ref.parent/'verified.json')=='{sha(ref.parent/'verified.json')}'
arms={{'incumbent':ref,'mixed':path}}
""")
    s=between(s,'    scores[tag]=dict(**parity_check','    prev[tag]=(mae,sq)',f"""    scores[tag]=dict(**parity_check,by_material=by_material,delta=delta,per_row=y.tolist())
    if tag=='incumbent':
        assert y.tolist()==t.read(ref.parent/'verified.json')['scores']['{tag}']['per_row']
""")
    save('assess.py',s)
    assert sha(CACHE/'manifest.json')==MANIFEST and sha(CACHE/'blocks.json')==MIX
    m=read(CACHE/'manifest.json')
    blocks=read(CACHE/'blocks.json')
    assert m['blocks']==MIX and m['old_manifest']==sha(BASE/'data/manifest.json')
    assert m['selection']==sha(CACHE/'selection.json') and m['pack']==sha(CACHE/'pack.py')
    oldblocks=json.loads(get('fast/blocks.json'))
    assert m['old_blocks']==original['fast/blocks.json']
    assert m['validation']==read(BASE/'data/manifest.json')['validation']
    audit=json.loads(get('audit.json'))
    assert audit['test']==sha(R/'test.json') and audit['train_val_overlap']==0
    save('fast/blocks.json',(CACHE/'blocks.json').read_bytes())
    assert len(blocks)==len({x['file'] for x in m['train']})==288
    for x in m['train']:
        slot=x['file']
        b=blocks[slot]
        assert b['source']==x['sha256'] and b['size']==72*x['count']
        if slot.startswith('2-'):
            assert b['file']==x['source']+'.zst' and b['file'].startswith('t80-')
            storage=CACHE/'private/blocks'
        else:
            assert b==oldblocks[x['source']]
            storage=BASE/'fast/blocks'
        assert (storage/b['file']).stat().st_size==b['length']
    put('audit.json',dict(manifest=MANIFEST,test=audit['test'],train_val_overlap=0,
        previous=original['audit.json'],excluded_selection=m['selection']))
    put('cache-check.json',dict(shards=len(blocks),sizes=True,manifest=MANIFEST,blocks=MIX,
        verification='New blocks checked at creation. All hashes checked on every read.'))
    put('sources.json',dict(variant=variant,source=name,parent=parent,fast=fast,inputs=inputs,
        model=weight,validation_initial=base_pf['scratch_init_loss'],old_score_tag=tag,
        verified=sha(ref.parent/'verified.json'),manifest=MANIFEST,blocks=MIX))
    print('Ready for preflight',tag,weight,MANIFEST)

if __name__=='__main__':
    assert not (R/'ready.json').exists()
    build(*sys.argv[1:])
