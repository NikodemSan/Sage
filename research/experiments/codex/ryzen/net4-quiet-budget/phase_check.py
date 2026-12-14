from window import *
p=read(ROOT/'plan.json')
co=read(ROOT/'cohort.json')
bound=read(ROOT/'boundaries.json')
raw=collect('boundary')
assert raw.keys()==bound['positions'].keys()
assert set(co['first'])=={v['id'] for v in co['rows'] if v['miss']}
assert len(collect('screen'))==len(p['tasks'])
assert len(collect('grade'))==len(read(ROOT/'selected.json'))
rows={}
for s in p['samples']:
    r=s['row']
    levels={label:[raw[k][d]['white']*(1 if r['sage_white'] else -1) for d in ('20','22')] for label,k in bound['links'][s['id']].items()}
    keys=s['tasks']
    miss=co['first'].get(s['id'])
    pair=next(j for j in p['samples'] if j['id']==s['paired'])
    rows[s['id']]=dict(group=s['group'],paired=s['paired'],same_start=pair['row']['fen']==r['fen'],same_colour=pair['row']['sage_white']==r['sage_white'],
        cases=len(keys),opening=r['opening'],score=r['score'],miss=miss,**levels,
        decline=[a-b for a,b in zip(levels['entry'],levels['end'])],book_decline=[a-b for a,b in zip(levels['book'],levels['end'])])
totals={}
for groupname in ('v9','Sage','neutral'):
    part=[r for r in rows.values() if r['group']==groupname]
    base=dict(games=len(part),flagged=sum(bool(r['miss']) for r in part),screens=sum(r['cases'] for r in part),
       flagged_distinct=len(set(r['miss'] for r in part if r['miss'])))
    for key in ('book','entry','end'):
        base[key+'_down']=sum(max(r[key])<=-70 for r in part)
        base[key+'_up']=sum(min(r[key])>=70 for r in part)
    for key in ('decline','book_decline'):
        base[key+'_70']=sum(min(r[key])>=70 for r in part)
        base[key+'_70_unflagged']=sum(min(r[key])>=70 and not r['miss'] for r in part)
    if groupname!='neutral':
        for same in (True,False):
            subset=[r for r in part if r['same_start']==same]
            base['same' if same else 'other']=dict(pairs=len(subset),same_side=sum(r['same_colour'] for r in subset),flags=sum(bool(r['miss']) for r in subset),neutral_flags=sum(bool(rows[r['paired']]['miss']) for r in subset))
    print(groupname,base)
    totals[groupname]=base
write(ROOT/'phase-check.json',dict(boundaries=sha(ROOT/'boundaries.json'),cohort=sha(ROOT/'cohort.json'),code=sha(Path(__file__)),rows=rows,totals=totals))

