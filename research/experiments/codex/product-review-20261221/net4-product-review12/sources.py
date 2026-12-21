"""Historical readout. No new predictions, fitting or searches. Use stored child-STM cp."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import numpy as np, json,hashlib
R=Path(__file__).resolve().parent
D=R.parent
S=D/'net4-sibling-source/pilot'
T=D/'net4-sibling-train/run'
L=D/'net4-sibling-labels'
P=D/'net4-product-pv-quality'
A=D/'net4-product-pv-source'
pins={}
def read(x):return json.loads(x.read_bytes())
def hold(p,expect=None):
    with p.open('rb') as f:x=hashlib.file_digest(f,'sha256').hexdigest()
    if expect:assert x==expect
    pins[p.relative_to(D).as_posix()]=x
    return p
def main():
    pr=read(hold(L/'probes.json','945695a62928e0531f3ec491fe6a0512f9bdda7f148f0408bfdab804bf64d769'))
    older=read(hold(T/'result.json','98d5507b8c891df641ca4162a2e1c5bb566e192a39a921ae01c630121432069e'))
    raw=dict(np.load(hold(T/'comparison.npz',older['checksums']['comparison.npz']),allow_pickle=False))
    cur=read(hold(P/'findings.json','bc6ca300dec88b0bb8b492dc467bc3079542bd2688d00a5474bd31f679f7d29c'))
    left=read(hold(S/'manifest.json','8228ff691c5b74ca4f546bb3aee71741ba75c2f94a38cddc96aaa8b8cad78f7a'))
    top=read(hold(A/'manifest.json','e25ebdaec863efe41f00560c886770d4bb54f1f724b6c22056995d02b9cb1a5e'))
    right=read(hold(A/'prepared.json',top['prepared']))
    assert len(pr)==1536 and np.array_equal(raw['sf18_frame'],[r['frame'] for r in pr])
    cp=np.array([x[1] for r in pr for x in r['child']],np.int32)
    assert np.all((cp[1::2]-cp[::2]>=10)&(cp[1::2]-cp[::2]<=180))
    parts=np.repeat([r['pieces'] for r in pr],2)
    white=np.repeat([not r['white'] for r in pr],2)
    frames=np.repeat(raw['sf18_frame'],2)
    groups=np.unique(frames)
    assert len(groups)==16
    draws=np.random.default_rng(20122621).multinomial(16,np.ones(16)/16,size=20000)
    result={}
    for budget in ['hi','lo']:
        sf=raw['sf18_'+budget].clip(-500,500)
        d=result[budget]={}
        for label,keep in [('all',parts>0),('7-20',parts<=20),('21-28',(parts>=21)&(parts<=28)),
                           ('29-32',parts>=29),('white',white),('black',~white)]:
            mae=lambda a:abs(a.clip(-500,500)-sf)[keep].astype(float)
            old=mae(raw['parent_teacher'])
            trial=mae(raw['trial_teacher'])
            archive=mae(cp)
            gain=old-archive
            g=frames[keep]
            num=draws@np.array([gain[g==f].sum() for f in groups])
            den=draws@np.array([np.sum(g==f) for f in groups])
            d[label]=dict(pairs=int(keep.sum())//2,parent=float(old.mean()),earlier_preference=float(trial.mean()),
                          archive=float(archive.mean()),gain=float(gain.mean()),
                          ci=np.quantile(num[den>0]/den[den>0],[.025,.975]).tolist())
    composition={}
    for kind in ('holdout','train'):
        q=left['arrays'][kind];t=right[kind]['rows']
        rows=[np.load(hold(path/item['path'],item['sha256']),mmap_mode='r') for path,item in [(S,q),(A,t)]]
        sample=[]
        for part in rows:
            counts=(part[:,:,:32]!=768).sum(2).ravel()
            sample.append(dict(rows=len(counts),low=int((counts<=20).sum()),
                          target=int(((counts>=21)&(counts<=28)).sum()),high=int((counts>28).sum())))
        composition[kind]=sample
    hold(R/'sources.py')
    data=json.dumps(dict(pins=pins,old=result,counts=composition),sort_keys=True,indent=2,allow_nan=False)+'\n'
    dest=R/'sources.json'
    if dest.exists():assert dest.read_text()==data
    else:dest.open('x',encoding='ascii',newline='\n').write(data)
    print(hold(dest),result['hi']['all'],result['lo']['all'])
    print({k:(v['parent'],v['archive']) for k,v in result['hi'].items()})
    print(composition)
if __name__=='__main__':main()
