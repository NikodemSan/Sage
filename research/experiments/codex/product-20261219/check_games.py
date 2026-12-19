from pathlib import Path
import json,hashlib,gzip,csv,io,re
from collections import Counter, defaultdict
def check(root):
 totals=defaultdict(Counter)
 rows=[]
 paths=sorted(root.rglob('match.pgn'))
 for path in paths:
  src=path.relative_to(root).as_posix()
  task=src.split('/')[0]
  log=path.with_suffix('.jsonl')
  data=log.read_bytes() if log.exists() else gzip.decompress(log.with_suffix('.jsonl.gz').read_bytes())
  events=Counter()
  records=[]
  for line in data.splitlines():
   obj=json.loads(line)
   events[obj['event']]+=1
   if obj['event']=='game':records.append(obj)
  pgn=path.read_text(encoding='utf-8-sig')
  games=re.split(r'(?m)(?=^\[Event ")',pgn)
  games=[g for g in games if g.strip()]
  assert len(records)==len(games),(src,len(records),len(games))
  totals[task]['move_events']+=events['move']
  for n,(game,g) in enumerate(zip(games,records),1):
   h=dict(re.findall(r'^\[(\w+) "([^"]*)"\]',game,re.M))
   if g['result']=='void':g['result']='*'
   for header,key in [('Round','pair'),('White','white'),('Black','black'),('Result','result'),('Termination','termination')]:
    assert h[header]==str(g[key]),(src,n,header,h[header],g[key])
   assert 'fen' not in g or h['FEN']==g['fen'],(src,n,'fen')
   assert game.strip().endswith(g['result']),(src,n,'outcome')
   score=g['sage_score']
   target={'net4-frontload-120p05':'frontload','net4-width512-fast-match':'fast512'}.get(task,'trial')
   assert target in {h['White'],h['Black']}
   s={'1-0':1,'0-1':0,'1/2-1/2':0.5,'*':None}[g['result']]
   if s is not None and target==h['Black']:s=1-s
   assert s==score,(src,n,s,score)
   outcome={1:'W',0.5:'D',0:'L',None:'void'}[s]
   totals[task][outcome]+=1
   totals[task]['termination/'+g['termination']]+=1
   rows.append((task,src,n,g['pair'],h.get('Opening',''),h['White'],h['Black'],h['Result'],outcome,g['termination'],g['played'],h['FEN']))
 out=io.StringIO();w=csv.writer(out,lineterminator='\n',delimiter='\t')
 w.writerow('study pgn number round opening white black result trial_outcome termination plies start_fen'.split())
 w.writerows(rows)
 return totals,out.getvalue().encode()
if __name__=='__main__':
 root=Path(__file__).resolve().parent
 x,y=check(root)
 assert (root/'games.tsv').read_bytes()==y
 assert json.loads((root/'game-counts.json').read_bytes())==x
 print('PGN headers, result markers and JSONL game records agree.',len(y.splitlines())-1,'games')
