from analyse import *
pr=[json.loads(l) for l in (R/'probe.jsonl').read_text().splitlines()]
assert [r['fen'] for r in pr]==fs[48:] and len(pr)==1536
valid=np.array([bool(r['it']) for r in pr]).reshape(-1,2).all(axis=1)
out={'paired_valid':int(valid.sum()),'threshold':{},'depths':{}}
def check(x):return x>=child('beta')
def bothscores(c):return (y1>=c)&(y2>=c)
def below(c):return (y1<c)&(y2<c)
beta=child('beta')
usable=both[:,None]&(abs(beta)<=300)
call=check(x['stand'])
bad=call&below(beta)&usable
missed=~call&bothscores(beta)&usable
print('usable, stand cutoff, disagree 2x, missed, sturdy wrong 50+',*[int(m.sum()) for m in (usable,usable&call,bad,missed,bad&below(beta-49))])
out['threshold'].update(usable=int(usable.sum()),cutoff=int((usable&call).sum()),both_against=int(bad.sum()),both_above_not_cut=int(missed.sum()),bad50=int((bad&below(beta-49)).sum()))
for tag,v in x.items():
    hits=check(v)
    out['threshold'][tag]=[int((hits&below(beta)&usable).sum()),int((~hits&bothscores(beta)&usable).sum())]
for depth in range(5):
    v=x['512'] if not depth else np.array([r['it'][min(depth,len(r['it']))-1]['score_cp'] if r['it'] else 0 for r in pr]).reshape(-1,2)
    nodes=np.array([r['it'][min(depth,len(r['it']))-1]['nodes'] if r['it'] and depth else 0 for r in pr])
    a=out['depths'][depth]=dict(nodesPerChild=float(nodes.mean()),total=int(nodes.sum()))
    for tag,y,m in [('30k',y1,inside(y1)),('120k',y2,inside(y2)),('big',y2,big)]:
        m=m&valid
        z=x['512']
        a[tag]=dict(n=int(m.sum()),mae=measure(abs(v-y).mean(axis=1),m),regret=measure(cost(v,y),m),delta=measure(cost(v,y)-cost(z,y),m),
            strict_miss=int(((d(y)*d(v)<0)&m).sum()),fixed=int(((d(y)*d(v)>0)&(d(y)*d(z)<0)&m).sum()),
            broken=int(((d(y)*d(v)<0)&(d(y)*d(z)>0)&m).sum()))
    a['flip50']=int((bad&below(beta-49)&~check(v)&valid[:,None]).sum())
    print(depth,a)
print(out['threshold'])
(R/'followup.json').write_text(json.dumps(out,indent=2))
(R/'sha256.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in R.iterdir() if p.suffix in ('.py','.json','.jsonl','.md') and p.name!='sha256.json'},indent=2))
