"""Second check of retained and supplemental games, including both phase boundaries."""
from collections import defaultdict,Counter
from freeze import T,S,derive
from original import F,E,O,R,read,sha,ORIG
from pathlib import Path
import json,math
import chess,chess.pgn
REC='87df5cb93487dd1c6c3ce9e63e93bdcea1e47e8354c61fe1bc1f31e54289b69b'
def replay(root,vroot,phase,plan,cpu,kept):
    lane=root/f'cpu{cpu}'
    vr=read(vroot/lane.name/'verification.json')
    assert vr['cpu']==cpu
    for f,h in vr['hashes'].items():assert sha(lane/f)==h
    schedule=plan['schedule'][str(cpu)]
    assert len(vr['games'])==len(schedule)
    first=(phase=='original')
    assert 0<kept<=len(schedule)
    out=[]
    with (lane/'match.pgn').open() as stream,(lane/'match.jsonl').open() as log:
        it=map(json.loads,log)
        setup=next(it)
        assert setup['cpu']==cpu and setup['event']=='setup' and setup['plan_sha256']==(ORIG if first else REC)
        assert setup['timing']==dict(initial_ms=120000,increment_ms=500,max_ply=600)==plan['timing']
        assert setup['dependencies']==plan['dependencies']
        for n,(g,r) in enumerate(zip(schedule,vr['games'],strict=True)):
            assert all(r[k]==v for k,v in g.items())
            assert g['arm']=='trial' and {g['white'],g['black']}=={'trial','control'}
            game=chess.pgn.read_game(stream)
            assert game and not game.errors and game.headers['TimeControl']=='120+0.5'
            b=game.board()
            assert b.fen()==g['fen'] and g['round']==int(game.headers['Round'])
            clocks=dict.fromkeys(['white','black'],120000.0)
            m={g[c]:Counter() for c in clocks}
            failed=first and n>=kept
            blank=failed and n>kept
            for c in clocks:
                v=next(it)
                assert (v['event'],v['colour'],v['pair'])==('init',c,g['round'])
                assert game.headers[c.title()]==v['engine']==g[c]
                if blank:
                    assert not v['accepted'] and v['error']=='worker_eof'
                else:
                    assert v['accepted'] and not v['error'] and v['ready']==dict(network=plan['weights'][g[c]],ready=True)
                    assert 0<=v['elapsed_ms']<=30000
                m[g[c]]['import_ms']=v['elapsed_ms']
            for move in game.mainline_moves():
                row=next(it)
                c='white' if b.turn else 'black'
                assert not blank and row['event']=='move' and not row['failure']
                assert row['engine']==g[c] and row['side']==c and row['pair']==g['round'] and row['ply']==b.ply()
                t=row['elapsed_ms']
                assert row['before_ms']==clocks[c] and 0<=t<=clocks[c]
                assert row['request']==dict(fen=b.fen(),time_left_ms=int(clocks[c]))
                assert math.isclose(row['after_ms'],clocks[c]+500-t,abs_tol=1e-7,rel_tol=1e-12)
                clocks[c]=row['after_ms']
                resp=row['response']
                assert resp['move']==move.uci() and b.is_legal(move) and not resp['fallback']
                met=m[g[c]]
                met.update(calls=1,ms=t,nodes=resp.get('nodes') or 0,tablebase=int(bool(resp.get('tablebase'))))
                met['max_ms']=max(met['max_ms'],t)
                met['min_ms']=min(met.get('min_ms',1e9),clocks[c]-500)
                b.push(move)
            if failed and not blank:
                w=next(it)
                c='white' if b.turn else 'black'
                assert w['event']=='move' and w['failure']=='wire_failure' and w['pair']==g['round']
                assert w['engine']==g[c] and w['ply']==b.ply() and w['before_ms']==clocks[c] and not w['response']
                assert w['request']==dict(fen=b.fen(),time_left_ms=int(clocks[c])) and 0<=w['elapsed_ms']<clocks[c]
            end=next(it)
            assert (end['event'],end['pair'],end['fen'],end['absolute_ply'],end['played'])==('game',g['round'],g['fen'],b.ply(),len(b.move_stack))
            term=end['termination']
            assert term==game.headers['Termination']==r['termination']
            assert end['result']==r['result'] and end['sage_score']==r['score']
            if failed:
                assert term==('init_failure' if blank else 'wire_failure')
                assert (r['result']=='void' and not b.move_stack) if blank else r['result']==('0-1' if b.turn else '1-0')
                continue
            assert {'threefold_repetition':b.is_repetition(3),'checkmate':b.is_checkmate(),
                    'insufficient_material':b.is_insufficient_material(),'fifty_moves':b.is_fifty_moves(),
                    'stalemate':b.is_stalemate(),'local_ply_cap':b.ply()>=600}[term]
            result=('0-1' if b.turn else '1-0') if b.is_checkmate() else '1/2-1/2'
            assert result==game.headers['Result']==r['result']
            score=.5 if result=='1/2-1/2' else int((g['white']=='trial')==(result=='1-0'))
            assert score==r['score']
            out.append(dict(r,cpu=cpu,source_run=phase,metrics=m))
        assert next(it,None) is None and chess.pgn.read_game(stream) is None
    assert len(out)==kept
    return out
def check_original():
    p=read(E/'plan.json')
    a=read(O/'audit.json')
    assert sha(E/'plan.json')==ORIG==read(E/'launch-verification.json')['plan_sha256']
    assert not read(O/'SUMMARY.json')['usable_as_strength_screen']
    for n,h in a['files'].items():assert sha(F/n)==h
    for arm,files in p['files'].items():
        for n,h in files.items():assert sha(F/'engines'/arm/n)==h
    result={}
    for k in p['lanes']:
        result[k]=replay(E,O,'original',p,k,a['failures'][str(k)]['kept'])
    assert sum(map(len,result.values()))==262
    return result
if __name__=='__main__':
    print(Counter(g['score'] for rows in check_original().values() for g in rows))
