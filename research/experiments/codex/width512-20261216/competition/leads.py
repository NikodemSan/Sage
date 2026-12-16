"""Exploratory reuse of the 13 December three-full-move lead definition."""
from collections import Counter
from pathlib import Path
import gzip
import json

def first_lead(plies, threshold):
    for end in range(11,41):
        # ply 16 is White's ninth turn. A missing score breaks the sequence.
        window = [plies.get(i) for i in range(2*end-6, 2*end)]
        if None in window:
            continue
        if min(window) >= threshold:
            return '512',end
        if max(window) <= -threshold:
            return '256',end
    return 'neither',41

def main(root):
    games = []
    for path in sorted((root/'evidence').glob('cpu*/match.jsonl.gz')):
        plies = {}
        with gzip.open(path) as f:
            for row in map(json.loads,f):
                if row['event']=='move':
                    score = row['response'].get('score_cp')
                    if score is not None:
                        plies[row['ply']] = score if row['engine']=='wide512' else -score
                if row['event']=='game':
                    games.append((plies,row['sage_score']))
                    plies = {}
    summ = json.loads((root/'evidence/SUMMARY.json').read_bytes())
    assert len(games) == summ['games']
    assert sum(s for _,s in games)/len(games)==summ['wide512_fraction']
    print(root.name,'first sustained lead by move, then W/D/L from 512 perspective')
    for threshold in (75,100,150):
        for cutoff in ([20,30,40] if threshold==100 else [40]):
            rows = Counter()
            for game,result in games:
                who,end = first_lead(game,threshold)
                rows[who if end<=cutoff else 'neither',result]+=1
            print(threshold,cutoff,{k:[rows[k,x] for x in (1,.5,0)] for k in ('512','256','neither')})

if __name__=='__main__':
    here=Path(__file__).resolve().parent
    for d in (here.parent/'match',here):
        main(d)
