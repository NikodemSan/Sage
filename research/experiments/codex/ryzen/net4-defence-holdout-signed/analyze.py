"""Verify signed-watch evidence and quantify the oracle-free candidate."""
from collections import Counter
from pathlib import Path
from statistics import median

from combined_cohort import FIRST, PREVIOUS, ROOT, chess, read, sha, write


def take(row):
    c=row['case']; b=chess.Board(c['fen']); bases=row['ordinary']; hist=c['logged']['response']
    result={k:c[k] for k in ('opening','round','control','arm','archive','source_index','source_experiment','score','ply')}
    result.update(id=row['id'],exact=row['archive_exact'],recorded=b.san(chess.Move.from_uci(hist['move'])),
                  primes=[sum(p['exact'] for p in row['prime']),len(row['prime'])], arms={})
    for k, a in {'ordinary':bases,**row['analyses']}.items():
        move=a['move']
        result['arms'][k]=dict(move=b.san(chess.Move.from_uci(move)),depth=a['depth'],score=a['score'],
                       nodes=a['info']['stats']['nodes'],watch=a['watch'],
                       oracle=[row['grade'][str(d)][move]['cp'] for d in (20,22)],window_history=a['info']['iterations'])
        if k!='ordinary':
            result['arms'][k].update(row['paired'][k])
    if row['reply']:
        b.push_uci(hist['move']); reply=chess.Move.from_uci(row['reply']); result['reply']=b.san(reply)
        result['quiet']=not (b.is_capture(reply) or b.gives_check(reply) or reply.promotion)
    return result


def summary(rows):
    stat=Counter()
    finished_ratios=[]
    for row in rows:
        a=row['arms']; b=a['ordinary']; probe=a['pv_reply_cap']
        stat['cases']+=1
        stat['exact']+=row['exact']
        stat['agreed reply']+=bool(row.get('reply'))
        stat['ordinary enters watched search']+=b['watch']['main']>0
        stat['ordinary searched reply']+=b['watch']['searched']>0
        stat['ordinary full']+=b['watch']['full']>0
        stat['lower completed depth']+=probe['depth']<b['depth']
        stat['oracle-free activated']+=probe['watch']['policy_count']>0
        if probe['depth']==b['depth']:
            finished_ratios.append(probe['nodes']/b['nodes'])
        for name in ('priority','reduction_only','pv_reply_cap'):
            if name in a:
                stat[name+' '+a[name]['result']]+=1
    result=dict(stat)
    if finished_ratios:
        result['median equal-depth node ratio']=median(finished_ratios)
        result['number at equal depth']=len(finished_ratios)
    return result


def changed_unfixed(rows):
    holdout=read(FIRST/'replays.json')['results']
    legacy=read(PREVIOUS/'replays.json')['results']
    for x in rows:
        original=(holdout if x['archive']=='selfplay' else legacy)[x['source_index']]['row']
        if x['arms']['ordinary']['watch']['main'] and not original['ordinary']['watch']['main']:
            yield dict(round=x['round'],archive=x['archive'],opening=x['opening'],control=x['control'],
                        trace_nodes=x['arms']['ordinary']['watch']['main'])


def run():
    path=ROOT/'replays.json'; replay=read(path)
    assert sha(ROOT/'replay-plan.json')==replay['plan']
    assert all(r['plan']==replay['plan'] for r in replay['results'])
    rows=[take(r['row']) for r in replay['results']]
    stats={}
    for held_out in (False,True):
        for control in (False,True):
            subset = [r for r in rows if (r['archive']=='selfplay')==held_out and r['control']==control]
            key=('held-out' if held_out else 'discovery') + (' controls' if control else ' mistakes')
            stats[key]=summary(subset)
            print(key,stats[key])
    for r in rows:
        a=r['arms']
        print(r['id'],r['archive'],r['round'],r['opening'],r['control'],r['exact'], r.get('reply'),
              [(k,v['move'],v['depth'],v['nodes'],v.get('delta_cp')) for k,v in a.items()])
    repairs=list(changed_unfixed(rows))
    print('newly visible:',repairs)
    write(ROOT/'summary.json',dict(replays=sha(path),groups=stats,cases=rows,now_visible=repairs))


if __name__=='__main__':
    run()
