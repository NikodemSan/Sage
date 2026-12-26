"""Verify the incomplete streams without printing or aggregating scores."""
from collections import defaultdict
import io
import json
import math
from pathlib import Path
import chess
import chess.pgn
from recount import raw,load,sha,game

R=Path(__file__).resolve().parent
O=R/'match/evidence'

def partial(plan,g,rows):
    b=chess.Board(g['fen'])
    clocks={colour:float(plan['timing']['initial_ms']) for colour in ['white','black']}
    for side in clocks:
        arm=g[side]
        row=next(rows)
        assert (row['event'],row['pair'],row['colour'],row['engine'])==('init',g['round'],side,arm)
        assert row['accepted'] and row['error'] is None and 0<=row['elapsed_ms']<=plan['import_limit_ms']
        assert row['ready']==dict(ready=True,network=plan['weights'][arm],arm=arm,eval=plan['files'][arm]['zeval.py'])
    for row in rows:
        side='white' if b.turn else 'black'
        assert not b.is_game_over() and not b.is_repetition(3) and not b.is_fifty_moves()
        assert (row['event'],row['pair'],row['side'],row['engine'])==('move',g['round'],side,g[side])
        assert row['ply']==b.ply() and not row['failure'] and row['white']==g['white']
        assert row['request']==dict(fen=b.fen(),time_left_ms=int(clocks[side]))
        assert row['before_ms']==clocks[side] and 0<=row['elapsed_ms']<=clocks[side]
        clocks[side]=clocks[side]-row['elapsed_ms']+plan['timing']['increment_ms']
        assert math.isclose(row['after_ms'],clocks[side],rel_tol=0,abs_tol=1e-7)
        assert not row['response']['fallback']
        b.push_uci(row['response']['move'])
    assert len(b.move_stack)>0 and not b.is_game_over() and not b.is_repetition(3) and not b.is_fifty_moves()
    assert b.ply()<plan['timing']['max_ply']
    return len(b.move_stack)

def audit():
    assert __debug__
    p=load(O/'plan.json')
    v=load(O/'launch-verification.json')
    h=sha(O/'plan.json')
    assert h==v['plan_sha256']==load(R/'frozen.json')['plans'][0]
    assert h=='dc781e753b8982cc70518e18e4da70a0f5e609e78442cdcf07c08c33416e32c6'
    assert load(O/'job-status.json')==dict(status='running',**load(O/'launch.json'))
    assert not (O/'SUMMARY.json').exists()
    data={}
    for cpu in p['lanes']:
        d=O/f'cpu{cpu}'
        content=raw(d/'match.jsonl')
        assert content.endswith(b'\n')
        rec=list(map(json.loads,content.splitlines()))
        seq=iter(rec)
        setup=next(seq)
        start=v['first_move_by_cpu'][str(cpu)]
        assert setup['event']=='setup' and setup['plan_sha256']==h and setup['cpu']==cpu
        assert setup['pid']==start['pid'] and start['affinity_mask']==1<<cpu
        assert setup['dependencies']==p['dependencies'] and setup['timing']==p['timing']
        complete=[r for r in rec if r['event']=='game']
        schedule=p['schedule'][str(cpu)]
        assert len(complete)<len(schedule)
        pgns=io.StringIO(raw(d/'match.pgn').decode('utf8'))
        metrics={k:defaultdict(list) for k in ('trial','control')}
        for g,row in zip(schedule[:len(complete)],complete,strict=True):
            expected=dict(g,termination=row['termination'],result=row['result'],score=row['sage_score'])
            game(p,seq,pgns,g,expected,metrics)
        assert chess.pgn.read_game(pgns) is None
        next_game=schedule[len(complete)]
        pending=partial(p,next_game,seq)
        total=sum(r['event']=='move' for r in rec)
        assert total==pending+sum(len(a['ms']) for a in metrics.values())
        data[str(cpu)]=dict(finished=len(complete),unfinished_round=next_game['round'],
            unfinished_moves=pending,checked_moves=total,hashes={n:sha(d/n) for n in ('match.pgn','match.jsonl')})
    record=dict(status='invalid_incomplete',strength_eligible=False,stale_job_status=True,plan=h,lanes=data,
                finished=sum(r['finished'] for r in data.values()),unfinished=len(data),
                checked_moves=sum(r['checked_moves'] for r in data.values()))
    assert (record['finished'],record['unfinished'],record['checked_moves'])==(113,6,12437)
    out=R/'interrupted.json'
    if out.exists():
        assert load(out)==record
    else:
        with out.open('xb') as f:
            f.write((json.dumps(record,sort_keys=True,indent=2)+'\n').encode())
    print(record['status'],record['finished'],record['unfinished'],record['checked_moves'])

if __name__=='__main__':
    audit()
