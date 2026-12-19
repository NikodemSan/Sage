from count import *
import numpy as np,gzip
files={}
def note(f):
    files[f.as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
for f in Path().glob('sig*.bin'):note(f)
assert len(files)==6
keys,n=np.unique(np.concatenate([np.fromfile(f,np.int64) for f in files]),return_counts=True)
def support(fen):
    b=chess.Board(fen)
    k=h(b)
    j=np.searchsorted(keys,k)
    assert 16<=b.ply()<40
    return int(n[j]) if j<len(n) and keys[j]==k else 0
sources=[Path('../sage-public-research/research/experiments/codex/width512-20261216/competition/evidence'),Path('../net4-epoch4-v9-120p05/evidence')]
rows=[]
for t,d in enumerate(sources):
    for f in sorted(d.glob('cpu*/match.jsonl*')):
        if f.name not in ('match.jsonl','match.jsonl.gz'):continue
        note(f)
        for l in (gzip.open(f) if f.suffix=='.gz' else open(f,'rb')):
            r=json.loads(l)
            if r['event']!='move' or r['ply']>=40:continue
            fen=r['request']['fen']
            rows.append(dict(test=t,engine=r['engine'],game=r['pair'],fen=fen,ply=r['ply'],move=r['response']['move'],ms=r['elapsed_ms'],count=support(fen)))
c=Path('../net4-width512-common')
for f in [c/'screen.json',c/'summary.json']:note(f)
stable=set(r['i'] for r in json.loads((c/'summary.json').read_text())['B']['stable'])
screen=[dict(i=r['i'],fen=r['fen'],count=support(r['fen']),flag=r['i'] in stable) for r in json.loads((c/'screen.json').read_text()) if 16<=chess.Board(r['fen']).ply()<40]
assert sum(r['flag'] for r in screen)==8
print('samples',len(screen),len(rows))
for cutoff in (1,3,10):
    print('support',cutoff,'rows',sum(n>=cutoff),'MB',round(np.count_nonzero(n>=cutoff)*16e-6,2),'screen hits/flags',sum(r['count']>=cutoff for r in screen),sum(r['count']>=cutoff and r['flag'] for r in screen))
    for test,e in sorted(set((r['test'],r['engine']) for r in rows)):
        a=[r for r in rows if r['test']==test and r['engine']==e]
        games=len(set(r['game'] for r in a))
        b=[r for r in a if r['count']>=cutoff]
        print(test,e,len(b),len(a),games,'games covered',len(set(r['game'] for r in b)),'avg',round(len(b)/games,3),round(sum(r['ms'] for r in b)/games/1000,3),'starts',sum(r['ply']==16 for r in b),sum(r['ply']==16 for r in a))
Path('coverage.json').write_text(json.dumps(dict(source=files,screen=screen,rows=rows)))
