"""Recount distribution by material from saved manifests, games and search traces."""
from pathlib import Path
import hashlib,json,platform
import numpy as np
R=Path(__file__).resolve().parent
D=R.parent
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert __debug__
files={}
def checked(p,h):
    assert sha(p)==h,p
    files[p.relative_to(D).as_posix()]=h
    return p
def read(p,h):
    return json.loads(checked(p,h).read_bytes())
def pcs(f):return sum(x.isalpha() for x in f.split()[0])
bins=[(1,8),(9,20),(21,24),(25,28),(29,32),(21,28),(21,32),(1,32)]
def band(x,l,h):return (x>=l)&(x<=h)
def main():
    md=read(D/'net4-scale812/data/manifest.json','da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0')
    def freq(z):
        b=np.array(z['piece_counts'])
        assert len(b)==33 and sum(b)==z['count'] and sum(b[:5])==0
        return b
    train=sum(freq(z) for z in md['train']);valid=freq(md['validation'])
    assert len(md['train'])==288 and train.sum()==811597824 and valid.sum()==262144
    v=md['validation']
    path=checked(D/'net4-scale812/data'/v['file'],v['sha256'])
    valrows=np.fromfile(path,dtype='<i2').reshape(-1,40)
    assert np.array_equal(np.bincount((valrows[:,4:36]!=768).sum(axis=1),minlength=33),valid)
    games=read(D/'net4-product-decisions/decisions.json','1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e')
    pc=np.array([x['decision']['pc'] for x in games])
    assert all(n==pcs(x['decision']['fen']) for n,x in zip(pc,games))
    missed=np.array([x['primary'] for x in games],bool)
    disag=np.array([not x['agreement'] for x in games],bool)
    elapsed=np.array([x['decision']['elapsed_ms'] for x in games])
    nodes=np.array([x['decision']['nodes'] for x in games])
    cf=np.array([abs(x['nom_cp']) for x in games])
    assert len(pc)==20648 and missed.sum()==100 and disag.sum()==8738
    data={}
    for l,h in bins:
        ok=band(pc,l,h)
        def totals(mask):
            return dict(n=int(mask.sum()),disagree=int(disag[mask].sum()),events=int(missed[mask].sum()))
        entry=dict(train=int(train[l:h+1].sum()),validation=int(valid[l:h+1].sum()),
              ms=float(elapsed[ok].sum()),nodes=int(nodes[ok].sum()),**totals(ok),
              limits={str(n):totals(ok&(cf<=n)) for n in [50,100,200]})
        data[f'{l}-{h}']=entry
        print(l,h,*[round(100*x,2) for x in [entry['train']/train.sum(),entry['validation']/valid.sum(),
            ok.mean(),entry['ms']/elapsed.sum(),entry['nodes']/nodes.sum()]],entry['n'],entry['events'],entry['limits']['100'])
    P=D/'net4-width512-depth-rows'
    m=read(P/'collection-sha256.json','9364e22490768fd21a4d8419ab53b9579527a66d3727dc1b65870737c3cd60f3')
    roots=read(P/'roots.json',m['roots.json'])
    samples={x:[] for x in ['A','B','quietA']}
    fenA={}
    for t in roots:
        g=t['group'];i=t['i'];fn=f'rows/{g}{i:03d}.npz'
        if g=='A':fenA[i]=t['root']['fen']
        with np.load(checked(P/fn,m[fn]),allow_pickle=False) as z:a=z['x']
        assert a.shape[1]==64
        samples[g].append((pcs(t['root']['fen']),a[a[:,21]==1,19]))
    F=D/'net4-width512-frontier'
    m=read(F/'sha256.json','7cc37a8ae6c2acdece683c45e384b0802273fbe18291ed894f1cd0db77fcb4e8')
    for r in read(F/'trace.json',m['trace.json']):
        assert fenA[r['i']]==r['root']['fen']
        cs=np.array([pcs(ch['fen']) for pair in r['pairs'] for ch in pair['children']])
        assert len(cs)==32
        samples['quietA'].append((pcs(r['root']['fen']),cs))
    search={}
    for g,rows in samples.items():
        assert len(rows)==dict(A=48,B=72,quietA=48)[g]
        assert sum(len(cs) for n,cs in rows)==dict(A=71190,B=83048,quietA=1536)[g]
        assert all(len(cs)>0 and cs.max()<=n and cs.min()>=2 for n,cs in rows)
        search[g]={}
        for l,h in bins:
            group=[cs for n,cs in rows if l<=n<=h]
            if not group:continue
            counts=np.concatenate(group)
            frac=np.asarray([(cs>=21).mean() for cs in group])
            x=dict(roots=len(group),observations=len(counts),many=int(sum(counts>=21)),mean_per_root=float(frac.mean()),
                   median_per_root=float(np.median(frac)),pc_histogram=np.bincount(counts,minlength=33).tolist())
            search[g][f'{l}-{h}']=x
            if l>=21 and h>=24:print(g,l,h,len(group),len(counts),round(100*frac.mean(),1),round(100*np.mean(counts>=21),1))
    testhash='bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'
    blockhash='5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d'
    versions=[
      ('width512','h512_812m','6d105b7f11ea6f340c13c3f4dd0dde2aa87e6847dfd1bcc508cd44d09033afc5'),
      ('width512-joint','joint512','117013dc5e0adc4b3abf0880692d7c2505159f8f26cc5ba7ba8c59289a526225'),
      ('width512-phase','h512_phase','f58435ec74a4abe4501590f602d658baf54ed66150efd114354ae4b4cf270ea6'),
      ('scale812','four','7fe6ae67eab13789eeef8a8e063f3d7abc309fec51847e0c5ff7d9855f99bc91'),
      ('product1024','product1024','283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242')]
    models={};errors={}
    for tag,model,digest in versions:
        parent=D/('net4-'+tag)
        test=read(parent/'test.json',testhash)
        checked(parent/'fast/blocks.json',blockhash)
        v=read(parent/'fast/run-4/verified.json',digest)
        for key,name in [(model,model)]+([('epoch4','epoch4')] if tag=='width512' else []):
            s=v['scores'][key]
            target=np.array([r['cp'] for r in test])
            err=np.abs(target-np.array(s['per_row']))
            assert len(err)==837 and abs(err.mean()-s['mae'])<1e-8
            errors[name]=err
            models[name]=dict(sha256=s['sha256'],validation=v['history'][-1] if key==model else None)
        if tag=='product1024':
            assert np.array_equal(errors['h512_812m'],np.abs(target-np.array(v['scores']['conventional512']['per_row'])))
    ids=[(r['source'],r['cpu'],r['game']) for r in test];u=sorted(set(ids));assert len(u)==165
    idx=np.array([u.index(k) for k in ids]);pc=np.array([pcs(r['fen']) for r in test])
    sample=np.random.default_rng(201226).integers(len(u),size=(10000,len(u)))
    comparisons={}
    for l,h in bins:
        ok=band(pc,l,h)
        denom=np.bincount(idx[ok],minlength=len(u))[sample].sum(axis=1)
        mae={k:float(z[ok].mean()) for k,z in errors.items()}
        comp=dict(n=int(ok.sum()),mae=mae)
        for ref in ['h512_812m','joint512']:
            gain=errors[ref]-errors['product1024']
            num=np.bincount(idx[ok],weights=gain[ok],minlength=len(u))[sample].sum(axis=1)
            ci=np.quantile(num[denom>0]/denom[denom>0],[.025,.975])
            comp['vs_'+ref]=[float(gain[ok].mean()),*ci.tolist()]
        comparisons[f'{l}-{h}']=comp
        if h==32 or (l,h)==(21,28):
            print(l,h,comp['n'],[round(mae[name],2) for name in ['h512_812m','joint512','product1024']],np.round(comp['vs_h512_812m'],2),np.round(comp['vs_joint512'],2))
    out=dict(versions=[platform.python_version(),np.__version__],sources=files,script=sha(Path(__file__)),
             exposure=data,search=search,models=models,errors=comparisons)
    blob=(json.dumps(out,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    p=R/'mix.json'
    if p.exists():assert p.read_bytes()==blob
    else:
        with p.open('xb') as f:f.write(blob)
if __name__=='__main__':main()
