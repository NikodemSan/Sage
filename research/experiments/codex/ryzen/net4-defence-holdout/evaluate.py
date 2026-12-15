"""Validate held-out replay provenance and tabulate scores, ranks and depth."""
from collections import Counter
from cohort import PREVIOUS, ROOT, chess, read, sha, write


def verdict(row, group):
    case = row['case']
    board=chess.Board(case['fen'])
    result={k:case[k] for k in ('archive','round','opening','arm','score','control','turn','ply')}
    result.update(id=row['id'],cohort=group,exact=row['archive_exact'])
    recorded=case['logged']['response']
    played=chess.Move.from_uci(recorded['move'])
    result['recorded']=board.san(played)
    after=board.copy(stack=False)
    after.push(played)
    if row['reply']:
        move=chess.Move.from_uci(row['reply'])
        result['reply']=after.san(move)
        result['reply_quiet']=not (after.gives_check(move) or after.is_capture(move) or move.promotion)
    result['prime']=[sum(p['exact'] for p in row['prime']),len(row['prime'])]
    result['arms']={}
    for k,r in {'ordinary':row['ordinary'],**row['analyses']}.items():
        if k not in ('ordinary','priority','reduction_only'):
            continue
        result['arms'][k]=dict(move=board.san(chess.Move.from_uci(r['move'])),depth=r['depth'],
                                nodes=r['info']['stats']['nodes'],watch=r['watch'],
                                oracle=[row['grade'][str(d)][r['move']]['cp'] for d in (20,22)])
        if k!='ordinary' and 'paired' in row:
            result['arms'][k].update(row['paired'][k])
    return result


def run():
    p=ROOT/'replays.json'; results=read(p)
    assert results['plan']==sha(ROOT/'replay-plan.json')
    assert all(x['plan']==results['plan'] for x in results['results'])
    prior=PREVIOUS/'full-replays.json'; discovery=read(prior)
    assert discovery['plan']==sha(PREVIOUS/'full-plan.json')
    rows=[verdict(x['row'],'held-out') for x in results['results']]
    groups={}
    for group in (False,True):
        selected=[x for x in rows if x['control']==group]
        stats=Counter()
        for x in selected:
            stats['cases']+=1
            stats['exact']+=x['exact']
            stats['agreed']+=bool(x.get('reply'))
            base=x['arms']['ordinary']['watch']
            stats['ordinary searched']+=bool(base['searched'])
            stats['ordinary full']+=bool(base['full'])
            for arm in ('priority','reduction_only'):
                if arm in x['arms']:
                    stats[arm+' '+x['arms'][arm]['result']]+=1
        print('controls' if group else 'mistakes',dict(stats))
        groups[str(group)]=dict(stats)
    for x in rows:
        trace=x['arms']['ordinary']['watch']
        print(x['id'],x['round'],x['opening'],x['control'],x['exact'],x['recorded'],x.get('reply'),
              {k:v for k,v in trace.items() if k in ('trace_depth','pick_depth','score_rank','legal_rank','history','see','reduction','full_depth','list','tt','reduced','full')},
              [(k,v['move'],v.get('delta_cp')) for k,v in x['arms'].items()])
    write(ROOT/'summary.json',dict(replays=sha(p),prior=sha(prior),groups=groups,
          held_out=rows,discovery=[verdict(x['row'],'discovery') for x in discovery['results']]))


if __name__=='__main__':
    run()
