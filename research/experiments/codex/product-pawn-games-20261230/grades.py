"""Summarize completed comparisons only. Keep the two interrupted ordinal matches out."""
from pathlib import Path
from hashlib import sha256
from collections import Counter, defaultdict
import json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
files={}
def read(p):
    b=p.read_bytes()
    files[p.relative_to(ROOT).as_posix()]=sha256(b).hexdigest()
    return json.loads(b)
def cases(path):
    if (path/'pairs.json').exists():
        for x in read(path/'pairs.json'):
            yield x['fen'],x['cp'],x['white'],x['black']
    else:
        audit={x['fen']:x['cp'] for x in read(path/'opening-audit.json')['audit'] if x['selected']}
        rounds=read(path/'match-scores.json')['rounds']
        d=defaultdict(dict)
        for x in rounds:
            f=x['fen']
            assert x['white'] not in d[f]
            d[f][x['white']]=x['score']
        assert len(rounds)==360 and set(d)==set(audit)
        for f,g in d.items():yield f,audit[f],g[True],g[False]

groups={'Product':'product-20261219/net4-product1024-independent',
        'Packed':'product-integer-confirm-20261226','Dense':'product-dense-confirm-20261227',
        'Compact':'product-runtime-games-20261229','Policy':'product-policy-games-20261229',
        'Ordinal':'product-pause-games-20261230','Pawn':'product-pawn-games-20261230'}
net=[23,3,-3,16,-9,0,11]
detail={}
seen=set()
for (name,source),expected in zip(groups.items(),net,strict=True):
    counts=defaultdict(Counter)
    for fen,cp,w,b in cases(ROOT/source):
        key=' '.join(fen.split()[:4])
        assert key not in seen and fen.split()[1]=='w'
        seen.add(key)
        # Candidate scores as White and Black. Match the two players as
        # the same colour on the same start. Keep zero grades separate.
        assert w in (0,.5,1) and b in (0,.5,1)
        for band in ['all','zero' if not cp else '1-19' if abs(cp)<20 else '20+',
                     'W' if cp>0 else 'B' if cp<0 else 'equal']:
            t=counts[band]
            t['pairs']+=1
            t['net']+=int(2*(w+b-1))
            if not cp:continue
            a,o=(w,b) if cp>0 else (b,w)
            t['candidate_favoured_wins']+=int(a==1)
            t['control_favoured_wins']+=int(o==0)
            t['candidate_upsets']+=int(o==1)
            t['control_upsets']+=int(a==0)
            t['favoured_win_difference']+=int(a==1)-int(o==0)
            t['upset_difference']+=int(o==1)-int(a==0)
    t=counts['all']
    assert t['pairs']==180 and t['net']==expected
    assert t['favoured_win_difference']+t['upset_difference']+counts['zero']['net']==expected
    detail[name]=counts
    print(name,t['candidate_favoured_wins'],t['control_favoured_wins'],t['candidate_upsets'],t['control_upsets'],
          [(k,counts[k]['pairs'],counts[k]['net']) for k in ['zero','1-19','20+','W','B']])
assert len(seen)==1260
archive=(ROOT/'portfolio-20261228/matches.tsv')
lines=archive.read_text().strip().splitlines()[1:]
files[archive.relative_to(ROOT).as_posix()]=sha256(archive.read_bytes()).hexdigest()
counts=[(r.split('\t')[2],int(r.split('\t')[3])) for r in lines]
counts+=[('120+0.5',2*detail[n]['all']['pairs']) for n in ('Compact','Policy','Ordinal','Pawn')]
report=dict(sources=files,comparisons=len(counts),games=sum(n for _,n in counts),
            long_games=sum(n for c,n in counts if c=='120+0.5'),disjoint_starts=len(seen),split=detail)
data=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode()
out=HERE/'grades.json'
if out.exists():assert out.read_bytes()==data
else:out.write_bytes(data)
