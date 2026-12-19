"""Time a strictly equivalent wider clone of the trained Product 1024 function."""
import json,hashlib,os,shutil
from pathlib import Path
R=Path(__file__).resolve().parent
C=R.parent/'net4-product1024-cost'
S=R.parent/'net4-product1024-export/engine'
I=R.parent/'net4-product1024-independent'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(C/'sha256.json')=='fae79b6793f454dc03b22e11c68717985a0667999676e35239729e379a1b7993'
assert sha(I/'evidence/plan.json')=='a1329144f0ffac163f0d1aa91f7d60b99172b461c352f046c926ad3c6d4ba575'
templates=json.loads((C/'sha256.json').read_bytes())
original=json.loads((I/'evidence/plan.json').read_bytes())['files']['trial']
assert original['weights.npz']=='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
pins={}
def src(c,f,m):
    p=c/f
    assert sha(p)==m[f],p
    pins[p.relative_to(R.parent).as_posix()]=m[f]
    return p
def text(f):return src(C,f,templates).read_text('utf8')
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def patch(s,a,b,t):
    i=s.index(a);j=s.index(b,i)
    return s[:i]+t+s[j:]
def put(f,s):
    if f.endswith('.py'):compile(s,f,'exec')
    with (R/f).open('x',encoding='utf8',newline='\n') as fp:fp.write(s)
def rewrite(s):
    return s.replace('1025','2049').replace('1024','2048').replace('512','1024').replace('8200','16392')
def clone(f):
    import numpy as np
    with np.load(f) as z:d={k:z[k] for k in z.files}
    for k in ('w1','b1'):
        a,b=np.split(d[k],2,axis=-1)
        d[k]=np.concatenate((a,a,b,b),axis=-1)
    w=d['w2'].reshape(8,1025)
    assert np.all(w==w.astype(np.int16))
    u,v=np.split(w[:,:-1].astype(np.int64),2,axis=1)
    d['w2']=np.hstack((u//2,u-u//2,v//2,v-v//2,w[:,[-1]])).astype(w.dtype).ravel()
    d['metadata']=np.array(json.dumps(dict(width=2048,clone_of=sha(f),trained=False,kind='parity clone')))
    np.savez(R/'product/weights.npz',**d)
def harness():
    s=text('run.py')
    s=patch(s,"    head,*rows=","def jobs():","    return {}\n")
    s=replace(s,",'counter8-verified.jsonl'","")
    s=replace(s,"                assert head['warm']['result']==ref[0]","""                if not i:control=head
                for k in ('digest','checks'):assert control[k]==head[k]
                assert head['warm']['result']==ref.setdefault(0,head['warm']['result'])""")
    s=replace(s,"row['result']==ref[task['i']]","row['result']==ref.setdefault(task['i'],row['result'])")
    return s
def worker():
    s=text('worker.py')
    s=patch(s,"    sl=acc[i,:,:512]","model=R/", """    if arm=='base':return acc[i,:,:1024]
    q=acc[i,:,:2048].reshape(2,2,2,512)
    assert np.array_equal(q[:,:,0],q[:,:,1])
    return q[:,:,0].reshape(2,1024)
""")
    s=replace(s,"h=1024 if arm=='product' else 512","h=2048 if arm=='product' else 1024")
    s=patch(s,"        if key in ('w1'","roots=json.loads","""        trial=getattr(e,key)
        if h==2048 and key in ('w1','b1'):
            q=trial.reshape(-1,2,2,512)
            assert np.array_equal(q[:,:,0],q[:,:,1])
            trial=q[:,:,0].reshape(w.shape)
        if h==2048 and key=='w2':
            q=trial.reshape(8,2049)
            wq=q[:,:-1].reshape(8,2,2,512).sum(axis=2)
            trial=np.column_stack((wq.reshape(8,-1),q[:,-1])).ravel()
        assert np.array_equal(w,trial)
""")
    s=patch(s,'refs=[json.loads','def search(i):','')
    s=patch(s,'    if i<24:','    row=dict(arm','')
    s=patch(s,"    reference=json.loads","    emit(dict(meta=meta,warm","""    assert validation['checks']['roots']==841 and validation['checks']['legal']==23859
""")
    return s
def report():
    s=text('report.py')
    s=patch(s,"ref,*searches=","assert len(rows)","""ref=rows[0]
searches=[None]*48
used=set()
for x in rows[6:]:
    req=x['req'];i=req['i']
    if req['arm']=='base' and req['rep']==0:searches[i]=x
    used.add((req['arm'],i,req['rep']))
assert len(used)==576
assert {r['meta']['arm'] for r in rows[:6]}=={'base','product'}
for r in rows[:6]:assert r['meta']['sha']==sha(R/r['meta']['arm']/'weights.npz')
for a in ('base','product'):
    for i in range(48):
        cs=[r['req']['cpu'] for r in rows[6:] if r['arm']==a and r['req']['i']==i]
        assert sorted(cs)==[4*(i%3)]*3+[4*(i%3)+2]*3
""")
    s=replace(s,"report['packageBytes']=sum(p.stat().st_size for p in (R/'product').glob('*') if p.is_file())","""report['packageBytes']=sum(p.stat().st_size for p in (R/'product').glob('*') if p.is_file())+obj['otherBytes']
report['control']='trained Product 1024 T13'
report['trial']='equivalent Product 2048 clone'
report['totalSByArm']=[a.sum()/1e9,b.sum()/1e9]""")
    return s.replace(">=-25",">=-20").replace("<=50000000","<50000000")
def build():
    os.environ['OPENBLAS_NUM_THREADS']='1'
    assert not (R/'inputs.json').exists()
    for d in ('base','product'):(R/d).mkdir()
    for f in ('agent.py','sl_spec.py','zboard.py','zeval.py','zengine.py','zsearch.py','weights.npz'):
        p=src(S,f,original)
        shutil.copyfile(p,R/'base'/f)
        if f=='weights.npz':clone(p)
        elif f in ('zengine.py','zeval.py'):put('product/'+f,rewrite(p.read_text('utf8')))
        else:shutil.copyfile(p,R/'product'/f)
    extra=sum(src(I/'engines/trial',k,original).stat().st_size for k in original if k.startswith('syzygy/') or k=='provenance.json')
    for n in ('test.json','roots.json'):shutil.copyfile(src(C,n,templates),R/n)
    for f,s in [('run.py',harness()),('worker.py',worker()),('oracle.py',rewrite(text('oracle.py'))),('report.py',report())]:put(f,s)
    data={p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.suffix in ('.md','.json','.py','.npz')}
    put('inputs.json',json.dumps(dict(hashes=data,otherBytes=extra,source=pins),indent=1,sort_keys=True))
if __name__=='__main__':build()

