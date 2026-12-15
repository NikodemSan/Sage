"""Post-hoc check of pre-endgame search scores from the recorded games only."""
import json
from pathlib import Path
for f in sorted(Path('evidence').glob('cpu*/match.jsonl')):
    moves=[]
    for r in map(json.loads,f.open()):
        if r['event']=='move':
            n=sum(c.isalpha() for c in r['request']['fen'].split()[0])
            cp=r['response']['score_cp']
            if n>8:moves.append((n,r['ply'],None if cp is None else cp if r['engine']=='scale812' else -cp))
        if r['event']=='game':
            if r['sage_score']!=.5:
                sign=1 if r['sage_score']==1 else -1
                print(r['pair'],'W' if sign==1 else 'L',moves[-1][:2],[None if s is None else s*sign for n,p,s in moves[-4:]])
            moves=[]

