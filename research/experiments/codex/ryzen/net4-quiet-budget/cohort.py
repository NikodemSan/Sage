from window import *
def candidates():
    p=read(ROOT/'plan.json')
    graded=collect('grade')
    assert set(graded)==set(read(ROOT/'selected.json'))
    tables=games()
    records=[]
    for s in p['samples']:
        for k in s['tasks']:
            if k not in graded: continue
            t=p['tasks'][k]; q=graded[k]; r=s['row']
            g=tables[r['archive']][r['round']]
            assert all(not obj['bounded'] and obj['depth']>=int(d) for d,grade in q.items() for obj in [grade['played'],grade['best']])
            gap=[q[d]['gap'] for d in ('20','22')]
            values=[q[d]['best']['cp'] for d in ('20','22')]
            miss=min(gap)>=40 and min(values)>=-100 and max(values)<=250
            sound=max(map(abs,gap))<=20 and min(values)>=-100 and max(values)<=250
            board=chess.Board(t['fen']); preferred=q['22']['best']['move']
            def quiet(m):
                m=chess.Move.from_uci(m)
                assert m in board.legal_moves
                return not board.is_capture(m) and not m.promotion
            first=quiet(preferred)
            board.push_uci(t['played'])
            lines=[j['played']['pv'][1:2] for j in q.values()]
            reply=lines[0][0] if lines[0] and lines[0]==lines[1] else None
            logged=g['moves'][len(t['prefix'])]
            assert logged['response']['move']==t['played'] and logged['request']['fen']==t['fen']
            records.append(dict(**t,id=s['id'],key=k,group=s['group'],arm=r['arm'],archive=r['archive'],round=r['round'],
                opening=r['opening'],logged=logged,grades=q,gap=gap,onset=s['onset'],miss=miss,control=sound,
                quiet_best=first,reply=reply,quiet_reply=bool(reply and quiet(reply)),preferred=preferred,
                prior_nodes=sum(x['response']['nodes'] or 0 for x in g['moves'][:len(t['prefix'])] if x['engine']==r['arm'])))
    return records
def freeze():
    rows=candidates()
    first={}
    for r in rows:
        if r['miss']:first.setdefault(r['id'],r)
    for groupname in ('v9','Sage','neutral'):
        rr=[r for r in first.values() if r['group']==groupname]
        print(groupname,len(rr),len(set(r['key'] for r in rr)),len(set(r['start'] for r in rr)),sum(r['quiet_reply'] for r in rr))
        for r in rr:print(r['id'],r['opening'],r['arm'],r['ply']//2+1,r['onset'],r['played'],r['preferred'],r['gap'],r['reply'],r['quiet_reply'])
    # Select up to 12 v9 setbacks and four other mistakes. One each per starting position.
    # Up to eight sound controls matched on opening first then move number, arm and colour.
    cases=[];used=set()
    for adverse,limit in ((True,12),(False,4)):
        quota=0
        for r in sorted(first.values(),key=lambda r:(not r['quiet_reply'],r['reply'] is None,not r['quiet_best'],r['id'])):
            if (r['group']=='v9')!=adverse or r['start'] in used or quota>=limit:continue
            cases.append(r);used.add(r['start']);quota+=1
    controls=[r for r in rows if r['control'] and r['group']!='v9' and r['id'] not in first and r['reply']]
    for r in cases[:8]:
        if not controls:break
        c=min(controls,key=lambda c:(c['start']!=r['start'],not c['quiet_reply'],abs(c['ply']-r['ply']),c['arm']!=r['arm'],c['ply']%2!=r['ply']%2,c['id']))
        cases.append(c)
        controls=[u for u in controls if u['start']!=c['start']]
    write(ROOT/'cohort.json',dict(plan=sha(ROOT/'plan.json'),code=sha(Path(__file__)),rows=rows,first={k:r['key'] for k,r in first.items()},cases=cases))
    print('cohort',len(cases),collections.Counter(r['arm'] for r in cases))
if __name__=='__main__':freeze()
