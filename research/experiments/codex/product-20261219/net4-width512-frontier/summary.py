from analyse import *
a=[json.loads(line) for line in (R/'full.jsonl').read_text().splitlines()]
assert len(a)==len(tr)==48
assert all(r['root']['fen']==f['fen'] and r['i']==f['i'] for r,f in zip(tr,a))
res={}
def ci(n,b):
    return np.round([100*(n.sum()/b.sum()-1),*np.percentile((weights@n/(weights@b)-1)*100,[2.5,97.5])],3).tolist()
for j in range(15):
    def arr(p,k):return np.array([r['it'][j][k] for r in p])
    z,v=arr(tr,'nodes'),arr(a,'nodes')
    q,t=arr(tr,'score_cp'),arr(a,'score_cp')
    u=arr(tr,'move')!=arr(a,'move')
    sy=s2[:48]
    m=abs(sy)<=300
    res[j+1]=dict(base=int(z.sum()),pv=int(v.sum()),nodes=ci(v,z),median_ratio=float(np.median(v/z)),moves=int(u.sum()),
       base_mae=float(abs(q-sy)[m].mean()),pv_mae=float(abs(t-sy)[m].mean()),base_bias=float((q-sy)[m].mean()),pv_bias=float((t-sy)[m].mean()))
    if j in (0,1,2,3,7,11,14):print(j+1,res[j+1])
print('full nodes',sum(o['nodes'] for o in tr),sum(o['nodes'] for o in a))
assert res[15]['base']==sum(o['nodes'] for o in tr) and res[15]['pv']==sum(o['nodes'] for o in a)
(R/'full.json').write_text(json.dumps(res,indent=2))
for tag in ['pv','nolmp']:
    for f in (R/tag).glob('*.*'):
        if f.name=='zsearch.py':continue
        assert f.read_bytes()==(R/'engine'/f.name).read_bytes()
(R/'sha256.json').write_text(json.dumps({p.relative_to(R).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in R.rglob('*') if p.suffix in ('.py','.json','.jsonl','.md','.npz') and p.name!='sha256.json'},indent=2))
