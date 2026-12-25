"""Descriptive fixed-node cross-checks. No post hoc spending thresholds."""
from resource_lane import pin
from build import R,read,sha,persist,verify,JUDGE, SF_SHA
import statistics


def main():
    pin(10)
    import chess
    lock=verify()
    d=read(R/'decisions.json')
    assert d['input']==lock and d['records']==sha(R/'judgements.json')
    source=read(R/'judgements.json')
    assert source['meta']['teacher']==SF_SHA
    rows={r['slot']:r for r in source['rows']}
    pairs=[read(R/('cap_'+k+'.json'))['rows'] for k in ('base','trial')]
    lines=[]
    positions=[]
    for t,a,b,item in zip(read(R/'cases.json'),*pairs,d['decisions'],strict=True):
        s=t['slot']
        assert s==a['slot']==b['slot']==item['slot']
        pos=chess.Board()
        for u in t['history']:
            pos.push_uci(u)
        assert pos.fen()==t['fen']
        x,y=a['result'],b['result']
        assert x==t['control'] and (x['move']!=y['move'])==(s in rows)
        for choice in (x,y):
            assert pos.parse_uci(choice['move'])
            for it in choice['iterations']:
                assert pos.parse_uci(it['move'])
        cp,expect=0,0
        if s in rows:
            rec=rows[s]
            assert rec['id']==t['id'] and set(rec['grades'])=={x['move'],y['move']}
            for mult,engine in [(-1,x),(1,y)]:
                grade=rec['grades'][engine['move']]
                trace=grade['trace']
                depth=max(row['depth'] for row in trace)
                last=[q for q in trace if q['depth']==depth][-1]
                assert grade['max_nodes']>=JUDGE or last['mate'] is not None
                expect+=mult*(last['wdl'][0]-last['wdl'][2])
                cp+=mult*max(-300,min(300,last['cp']))
                child=pos.copy()
                for m in last['pv']:
                    child.push_uci(m)
                if abs(engine['score_cp'])>29000 and engine['nodes']<163840:
                    lines.append(dict(slot=s,engine_score=engine['score_cp'],move=engine['move'],
                                      judge_mate=last['mate'],pv=last['pv'],line_ends_in_mate=child.is_checkmate()))
        assert cp==item['delta_cp'] and abs(expect/2000-item['delta_expect'])<1e-10
        positions.append((cp,expect/2000,t['pieces']))
    def summarize(g):
        return dict(n=len(g),sum_cp=sum(t[0] for t in g),mean_cp=statistics.mean(t[0] for t in g),
                    mean_expected=statistics.mean(t[1] for t in g),
                    bounded_40=statistics.mean(max(-40,min(40,t[0])) for t in g),
                    bounded_100=statistics.mean(max(-100,min(100,t[0])) for t in g))
    by_band={('%d-%d'%(lo,hi)):summarize([t for t in positions if lo<=t[2]<=hi])
             for lo,hi in [(3,12),(13,20),(21,28),(29,32)]}
    total=summarize(positions)
    assert abs(total['mean_cp']-d['all']['cp']['mean'])<1e-12
    s=sorted(positions)
    report=dict(script=sha(R/'sensitivity.py'),records=sha(R/'decisions.json'),all=total,phase=by_band,
        remove_two_best=summarize(s[:-2]),remove_two_worst=summarize(s[2:]),
        trim_two_each_side=summarize(s[2:-2]),early_stops=lines)
    persist(R/'sensitivity.json',report)
    print(total,by_band,lines)


if __name__=='__main__':
    assert __debug__
    main()
