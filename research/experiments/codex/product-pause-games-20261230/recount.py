"""Independent replay of a verified match. Accepts lossless public compressed logs."""
from collections import Counter
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

import chess
import chess.pgn


def raw(path):
    if path.is_file():
        return path.read_bytes()
    return gzip.decompress(Path(str(path)+'.gz').read_bytes())


def sha(path):
    return hashlib.sha256(raw(path)).hexdigest()


def load(path):
    return json.loads(raw(path))


def finish(board,limit):
    outcome=board.outcome()
    if outcome is not None:
        return outcome.termination.name.lower(),outcome.result()
    if board.is_repetition(3):
        return 'threefold_repetition','1/2-1/2'
    if board.is_fifty_moves():
        return 'fifty_moves','1/2-1/2'
    assert board.ply()>=limit
    return 'ply_cap','1/2-1/2'


def game(plan,rows,pgns,declared,replayed,metrics):
    item=chess.pgn.read_game(pgns)
    assert item is not None and not item.errors
    assert item.headers['TimeControl']=='120+0.5' and int(item.headers['Round'])==declared['round']
    assert item.headers['Opening']==declared['opening']
    board=item.board()
    assert board.is_valid() and board.fen()==declared['fen']
    assert all(replayed[k]==v for k,v in declared.items())
    clock={k:float(plan['timing']['initial_ms']) for k in ('white','black')}
    for c in clock:
        tag=declared[c]
        row=next(rows)
        assert (row['event'],row['pair'],row['colour'],row['engine'])==('init',declared['round'],c,tag)
        assert item.headers[c.title()]==tag and row['accepted'] and row['error'] is None
        assert row['ready']==dict(ready=True,network=plan['weights'][tag],arm=tag,eval=plan['files'][tag]['zeval.py'])
        assert 0<=row['elapsed_ms']<=plan['import_limit_ms']
        metrics[tag]['import_ms'].append(row['elapsed_ms'])
    for m in item.mainline_moves():
        row=next(rows)
        c='white' if board.turn else 'black'
        tag=declared[c]
        assert (row['event'],row['pair'],row['side'],row['engine'])==('move',declared['round'],c,tag)
        assert row['ply']==board.ply() and not row['failure'] and row['white']==declared['white']
        assert row['request']==dict(fen=board.fen(),time_left_ms=int(clock[c]))
        spent=row['elapsed_ms']
        assert row['before_ms']==clock[c] and 0<=spent<=clock[c]
        clock[c]=clock[c]-spent+plan['timing']['increment_ms']
        assert math.isclose(row['after_ms'],clock[c],rel_tol=0,abs_tol=1e-7)
        ans=row['response']
        assert not ans['fallback'] and ans['move']==m.uci() and board.is_legal(m)
        for k,x in [('ms',spent),('nodes',ans.get('nodes')),('depth',ans.get('depth'))]:
            if x is not None:
                metrics[tag][k].append(x)
        board.push(m)
    row=next(rows)
    assert row['event']=='game' and row['pair']==declared['round'] and row['fen']==declared['fen']
    assert row['played']==len(board.move_stack) and row['absolute_ply']==board.ply()
    assert row['white']==declared['white'] and row['black']==declared['black']
    term,result=finish(board,plan['timing']['max_ply'])
    assert term==item.headers['Termination']==row['termination']==replayed['termination']
    assert result==item.headers['Result']==row['result']==replayed['result']
    white=declared['white']=='trial'
    score=.5 if result=='1/2-1/2' else int((result=='1-0')==white)
    assert score==row['sage_score']==replayed['score']
    return dict(round=declared['round'],fen=declared['fen'],opening=declared['opening'],white=white,
                score=score,termination=term,plies=len(board.move_stack))


def replay(root,half,metrics):
    assert half==0
    label='match'
    folder=root/label
    out=folder/'evidence'
    plan=load(out/'plan.json')
    summary=load(out/'SUMMARY.json')
    verified=load(out/'launch-verification.json')
    assert load(out/'job-status.json')==dict(status='verified',summary='SUMMARY.json')
    assert sha(out/'plan.json')==summary['plan_sha256']==verified['plan_sha256']
    assert plan['half']==half and plan['games_planned']==summary['games']==360
    assert not load(folder/'spec.json')['dry']
    assert plan['source']['pins']==plan['files']==load(folder/'pins.json')
    assert plan['threads']==1 and plan['lanes']==[0,2,4,6,8,10]
    for k,h in plan['harness'].items():
        assert sha((folder if (folder/k).is_file() else root)/k)==h
    if (folder/'engines').is_dir():
        for arm,files in plan['files'].items():
            for k,h in files.items():
                assert sha(folder/'engines'/arm/k)==h
        for k,h in plan['diagnostics'].items():
            assert sha(root.parent/'net4-product-new-ordinal-check'/k)==h
    from checkpoints import complete
    complete(out,plan,sha(out/'plan.json'),raw)
    data=[]
    for cpu in plan['lanes']:
        lane=out/f'cpu{cpu}'
        v=load(lane/'verification.json')
        assert all(sha(lane/k)==h for k,h in v['hashes'].items())
        start=verified['first_move_by_cpu'][str(cpu)]
        assert start['affinity_mask']==1<<cpu
        records=map(json.loads,raw(lane/'match.jsonl').splitlines())
        setup=next(records)
        assert setup['event']=='setup' and setup['plan_sha256']==summary['plan_sha256']
        assert setup['cpu']==cpu and setup['pid']==start['pid'] and setup['timing']==plan['timing']
        assert setup['dependencies']==plan['dependencies']
        pgns=io.StringIO(raw(lane/'match.pgn').decode('utf-8'))
        schedule=plan['schedule'][str(cpu)]
        assert len(schedule)==60 and schedule[0]['round']==start['round']
        for spec,g in zip(schedule,v['games'],strict=True):
            data.append(dict(cpu=cpu,**game(plan,records,pgns,spec,g,metrics)))
        assert next(records,None) is None and chess.pgn.read_game(pgns) is None
    scores=[r['score'] for r in data]
    assert Counter(x['termination'] for x in data)==summary['terminations']
    assert all(scores.count(v)==summary['trial_wdl'].get(k,0) for v,k in [(0,'loss'),(.5,'draw'),(1,'win')])
    assert sum(scores)/360==summary['trial_fraction'] and summary['usable_as_strength_screen']
    data.sort(key=lambda x:x['round'])
    assert [x['round'] for x in data]==list(range(1,361))
    totals=[int((r['score']+s['score'])*2) for r,s in zip(data[::2],data[1::2],strict=True)]
    assert [totals.count(i) for i in range(5)]==summary['pentanomial']
    return data
