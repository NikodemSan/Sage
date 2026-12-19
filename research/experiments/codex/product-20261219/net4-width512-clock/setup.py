import random,hashlib,shutil,json,gzip,collections
from pathlib import Path
import chess
R=Path(__file__).resolve().parent
D=R.parent
A=R/'engine'
E=D/'sage-public-research/research/experiments/codex/width512-20261216/competition/evidence'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
shutil.copytree(D/'net4-width512-regions11/k8',A,ignore=shutil.ignore_patterns('__pycache__'))
assert sha(A/'weights.npz')=='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982'
p=A/'zengine.py'
s=p.read_text(encoding='utf8')
a='            limit = soft_ms * factor\n            if elapsed > limit:\n                break'
assert s.count(a)==1
s=s.replace(a,'''            iterations[-1]['factor']=factor
            spent=int(self.sinfo[zs.SI_NODES])
            if all(any(row['nodes'] > min(hard,soft*row['factor']) for row in iterations)
                    for soft,hard in self.virtual):
                break''')
p.write_text(s,newline='\n',encoding='utf8')
def budget(t,ply,front):
    tl=max(int(t)-150,50)
    soft=tl/max(14,32-ply//4)+450
    if front and ply<56:soft*=1.5
    soft=min(soft,tl*0.25)
    hard=min(tl*0.4,soft*4)
    if tl<3000:soft,hard=min(soft,tl*.08),min(hard,tl*.2)
    return [max(soft,5),max(hard,10)]
games=collections.defaultdict(list)
hist=collections.defaultdict(list)
files={}
openings=collections.defaultdict(set)
for f in sorted(E.glob('cpu*/match.jsonl.gz')):
    files[f.relative_to(E).as_posix()]=sha(f)
    for line in gzip.open(f):
        r=json.loads(line)
        if r['event']!='move':continue
        key=r['pair'],r['white']
        if r['ply']==16:openings[r['request']['fen']].add(key)
        assert not r['failure']
        hist[key].append(r['request']['fen'])
        if r['engine']=='wide512':games[key].append(r)
assert len(games)==144 and sum(map(len,games.values()))==8237
rng=random.Random(171228)
rows=[]
clocks=[]
for j,(key,g) in enumerate(sorted(games.items())):
    t=120000.0
    assert g[0]['ply'] in [16,17]
    cells=[[],[],[]]
    times=[]
    for k,r in enumerate(g):
        fen=r['request']['fen']
        b=chess.Board(fen)
        ply=r['ply']
        assert ply==b.ply() and ply==g[0]['ply']+k*2
        a=budget(r['before_ms'],ply,False)
        f=budget(t,ply,True)
        dt=r['elapsed_ms']
        nodes=r['response']['nodes']
        ok=nodes>=10000 and not r['response']['tablebase']
        new=min(f[1],dt*f[0]/a[0]) if ok else dt
        assert 0<=new<t
        cell=min(2,k//20)
        if ok and len(b.piece_map())>=9:
            seq=hist[key][g[0]['ply']-16:ply-16]
            assert len(seq)==2*k
            cells[cell].append(dict(game=j,pair=key[0],white=key[1],k=k,cell=cell,fen=fen,history=seq,A=a,F=f,played=r['response']['move'],elapsed=dt,originalNodes=nodes))
        times.append(dict(k=k,start=r['before_ms'],projected=t,time=dt,new=new,oldEnd=r['after_ms'],newEnd=t-new+500))
        t=t-new+500
    clocks.append(times)
    for c in cells:
        if c:rows.append(dict(i=len(rows),weight=len(c),**rng.choice(c)))
for name,val in [('sample',rows),('clocks',clocks),('sources',files)]:
    (R/(name+'.json')).write_text(json.dumps(val,indent=1))
print(len(rows),sum(r['weight'] for r in rows),min(t['newEnd'] for g in clocks for t in g))

assert len(openings)==72 and all(len(v)==2 and len(set(c for _,c in v))==2 for v in openings.values())
idx={pair:i for i,v in enumerate(openings.values()) for pair,c in v}
(R/'pairs.json').write_text(json.dumps(idx))
