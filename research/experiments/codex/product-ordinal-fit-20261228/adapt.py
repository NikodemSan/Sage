"""Make an isolated student using the incumbent architecture and a new calibrated objective."""
from pathlib import Path
import hashlib
import json
import sys

assert __debug__ and sys.version_info[:3]==(3,12,10)
R=Path(__file__).resolve().parent
D=R.parent
BASE=D/'net4-scale812'
SOURCES={
    't13':('net4-product1024','product1024','d2e50a8d8bb80e8872222d0640cad9b9f37dd8c33f2d444d0e54f841cb014f08',
           '0cf10700f26691d2b4cf16ab58cf0960f0bec542810cd9f0da9712e712a0d579'),
}
CACHE=BASE/'data'
MANIFEST='da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'
BLOCKS='5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d'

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
    assert variant=='t13'
    save('deltas.py',path_setup(text('deltas.py')))
    s=text('fast/worker.py')
    if 'sys.path.insert(0,str(H))' not in s:
        s=replace(s,'sys.path.insert(0,str(H.parent))','sys.path.insert(0,str(H))\nsys.path.insert(0,str(H.parent))')
    s=replace(s,'    loss=d.loss(net,rows)',"""    import objective
    first,second,base,bk,sc,outcome=d.unpack(rows)
    pred=net(first,second,base,bk)
    loss=objective.loss(pred,sc,outcome,bk)""")
    save('fast/worker.py',s)
    s=text('train_cuda.py')
    s=replace(s,"dataset='official-stockfish/master-binpacks'","dataset='official-stockfish/master-binpacks',\n                                    objective='ordinal-v1',formula=sha(ROOT/'objective.py')")
    save('train_cuda.py',s)
    save('fast/cache.py',text('fast/cache.py').split('def create(rec):')[0].rstrip()+'\n')
    s=path_setup(text('pipeline.py'))
    s=between(s,"        assert set(audit['scores'])==","        assert all(x['exact']==837", """        assert set(audit['scores'])=={'incumbent','ordinal'}
        assert delta['direct']['queries']==25541
""")
    save('pipeline.py',s)
    s=path_setup(text('assess.py'))
    s=between(s,"ref=R.parent/","for tag,p in arms.items():",f"""ref=R.parent/'{name}/fast/run-4/epoch-4.npz'
assert t.sha(ref)=='{weight}' and epochs==4
assert t.sha(ref.parent/'verified.json')=='{sha(ref.parent/'verified.json')}'
arms={{'incumbent':ref,'ordinal':path}}
""")
    s=between(s,'    scores[tag]=dict(**parity_check','    prev[tag]=(mae,sq)',f"""    scores[tag]=dict(**parity_check,by_material=by_material,delta=delta,per_row=y.tolist())
    if tag=='incumbent':
        assert y.tolist()==t.read(ref.parent/'verified.json')['scores']['{tag}']['per_row']
""")
    save('assess.py',s)
    assert sha(CACHE/'manifest.json')==MANIFEST and original['fast/blocks.json']==BLOCKS
    m=read(CACHE/'manifest.json')
    save('fast/blocks.json',get('fast/blocks.json'))
    blocks=read(R/'fast/blocks.json')
    save('audit.json',get('audit.json'))
    audit=read(R/'audit.json')
    assert audit['test']==sha(R/'test.json') and audit['train_val_overlap']==0
    assert audit['manifest']==MANIFEST
    assert len(blocks)==len({x['file'] for x in m['train']})==288
    for x in m['train']:
        b=blocks[x['file']]
        assert b['source']==x['sha256'] and b['size']==72*x['count']
        assert (BASE/'fast/blocks'/b['file']).stat().st_size==b['length']
    put('cache-check.json',dict(shards=len(blocks),sizes=True,manifest=MANIFEST,blocks=BLOCKS,
        verification='Original T13 archive. Hashes checked on every read.'))
    put('sources.json',dict(variant="ordinal",source=name,parent=parent,fast=fast,inputs=inputs,
        model=weight,validation_initial=base_pf['scratch_init_loss'],old_score_tag=tag,
        verified=sha(ref.parent/'verified.json'),manifest=MANIFEST,blocks=BLOCKS,objective=sha(R/'objective.py')))
    print('Ready for preflight',tag,weight,MANIFEST)

if __name__=='__main__':
    assert not (R/'ready.json').exists()
    build('t13')
