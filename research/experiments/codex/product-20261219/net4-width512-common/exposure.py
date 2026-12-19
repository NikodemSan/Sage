from study import *
from collections import Counter
teacher={r['key']:r for k in (6,10) for r in lines(P/f'reference/{k}.jsonl')}
screen=read(R/'screen.json')
stable={r['i'] for r in read(R/'summary.json')['B']['stable']}
res={}
for label,sel in [('<=15',lambda a:a['pieces']<=15),('16-21',lambda a:16<=a['pieces']<=21),('22+',lambda a:a['pieces']>=22),('move<=20',lambda a:chess.Board(a['fen']).fullmove_number<=20),('move>20,16+',lambda a:chess.Board(a['fen']).fullmove_number>20 and a['pieces']>15)]:
    group=[a for a in screen if sel(a)]
    t={}
    for cap in [100,200,300,10000]:
        rows=[r for r in group if abs(teacher[str(r['i'])+'-0']['trace'][-1]['cp'])<=cap]
        x=sum(r['loss']['B'][0] for r in rows)
        d=dict(n=len(rows),loss=x,mean=round(x/len(rows),3),screen=sum(large(r['loss']['B']) for r in rows),stable=sum(a['i'] in stable for a in rows),disagree=sum(not a['agree'] for a in rows))
        t[cap]=d
        if cap in (200,10000):print(label,cap,d)
    res[label]=t
print([(i,chess.Board(screen[i]['fen']).fullmove_number,teacher[str(i)+'-0']['trace'][-1]['cp']) for i in sorted(stable)])
dump('exposure.json',res)

