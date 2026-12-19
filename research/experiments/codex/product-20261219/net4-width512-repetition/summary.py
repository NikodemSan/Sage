from audit import *
import numpy as np
rows=json.loads((R/'cases.json').read_bytes())
scores={r['i']:r for r in load(120000)}
assert set(scores)=={r['i'] for r in rows if r['exits']}
deeper={r['i']:r for r in load(800000)}
last={r['i']:r for r in load(3000000)}
assert {i for i,t in scores.items() if t['exit']['cp']>=40}==set(deeper)
assert {i for i,t in deeper.items() if t['exit']['cp']>=40}==set(last)
flags=[i for i,t in last.items() if min(t['exit']['cp'],deeper[i]['exit']['cp'])>=80 and deeper[i]['exit']['cp']-deeper[i]['played']['cp']>=50]
v=np.array([s['exit']['cp'] for s in scores.values()])
best={}
for i,s in scores.items():
    g=rows[i]['game']
    best[g]=max(best.get(g,-50000),s['exit']['cp'])
q=np.array(list(best.values()))
out=dict(repeats=len(rows),games=len(set(r['game'] for r in rows)),exits=len(scores),gamesExits=len(best),directDraw=sum(r['draw'] for r in rows),
        cuts={str(t):[int(sum(v>=t)),int(sum(q>=t))] for t in [-100,-50,-20,0,10,20,40,80]},
        gameBest=np.percentile(q,[0,10,25,50,75,90,100]).tolist(),allExit=np.percentile(v,[0,10,25,50,75,90,100]).tolist(),flags=flags)
print(out)
for i,s in deeper.items():print(i,rows[i]['game'],rows[i]['ply'],rows[i]['move'],scores[i]['exit']['cp'],s['exit']['cp'],s['played']['cp'])
(R/'metrics.json').write_text(json.dumps(out,indent=2))
(R/'sha256.json').write_text(json.dumps({p.relative_to(R).as_posix():sha(p) for p in R.rglob('*') if p.suffix in ('.py','.json','.jsonl','.md','.npz') and p.name!='sha256.json'},indent=2))
