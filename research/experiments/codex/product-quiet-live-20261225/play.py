"""Replay with full histories and a fresh engine state per root."""
import hashlib
import json
import sys
import time
from build import R,ARMS,LIMIT,read,sha,verify,persist
from resource_lane import pin


def load(kind):
    assert kind in ARMS and 'zengine' not in sys.modules
    verify([kind])
    folder=R/kind
    sys.path.insert(0,str(folder))
    import zengine, zboard, zsearch, zeval, numpy, chess, numba, llvmlite
    for m in (zengine,zboard,zsearch,zeval):
        assert folder in type(R)(m.__file__).parents
    if kind.endswith('trial'):
        import zquiet
        assert folder in type(R)(zquiet.__file__).parents
    assert zsearch.TT_BITS==23 and zsearch.FAST_LEGAL and zsearch.CORRECTIONS
    e=zengine.Engine(str(folder/'weights.npz'))
    assert e.mode==1 and e.tt.nbytes==128*1024**2
    versions=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
                  chess=chess.__version__,llvmlite=llvmlite.__version__)
    return e, versions


def board(row):
    import chess
    b = chess.Board()
    for m in row['history']:
        b.push_uci(m)
    assert b.fen()==row['fen'] and len(b.piece_map())==row['pieces']
    return b


def clean(move,score,depth,info):
    return dict(move=move,score_cp=int(score),depth=int(depth),stats=info['stats'],
        partial=bool(info['partial_iteration_used']),nodes=info['stats']['nodes'],
        iterations=[{k:v for k,v in it.items() if k!='ms'} for it in info['iterations']])


def play(e,t,kind):
    import chess, zboard as zb, zsearch as zs
    cap=kind.startswith('cap_')
    e.new_game()
    for n in 'sinfo tinfo mvbuf scbuf ss killers acc sbuf'.split():
        getattr(e,n).fill(0)
    e.bd,e.st,e.undo,e.hs=zb.new_state()
    e.last_move=0
    e.last_info={}
    e.last_fen=''
    e.abort=False
    b=chess.Board()
    for m in t['history']:
        zb.set_fen(e.bd,e.st,b.fen())
        e.game_hashes.append(int(zb.compute_hash(e.bd,e.st)))
        b.push_uci(m)
    history=e.game_hashes.copy()
    fen=b.fen()
    assert fen==t['fen'] and len(b.piece_map())==t['pieces']
    start=time.perf_counter_ns()
    cpu=time.process_time_ns()
    move,score,depth=e.search(fen,1000000,1000000,max_depth=64 if cap else 14,allow_rescue=False)
    cpu=time.process_time_ns()-cpu
    wall=time.perf_counter_ns()-start
    assert wall>0 and b.parse_uci(move)
    assert e.game_hashes[:-1]==history and len(e.game_hashes)==len(history)+1
    assert e.st[zb.ST_PLY]==0 and zb.compute_hash(e.bd,e.st)==e.game_hashes[-1]
    assert zb.move_to_uci(e.last_move)==move
    info=e.last_info
    assert not info['fallback'] and not info['anti_repeat']['triggered'] and not info['forced_move']
    assert score==info['score_cp'] and depth==info['depth'] and len(info['iterations'])==depth
    rec=clean(move,score,depth,info)
    if cap:
        assert (rec['nodes']==LIMIT and rec['stats']['stop']) or (
            rec['nodes']<LIMIT and not rec['stats']['stop'] and abs(score)>zs.MATE_BOUND)
        if kind=='cap_base':
            assert rec==t['control'],t['id']
    else:
        assert not rec['stats']['stop'] and (depth==14 or abs(score)>zs.MATE_BOUND)
        assert not rec['partial']
    return dict(result=rec,wall_ns=wall,cpu_ns=cpu)


def capped(kind):
    assert __debug__ and kind in ('cap_base','cap_trial')
    lane=pin(10)
    lock=verify([kind])
    e,versions=load(kind)
    meta=dict(kind=kind,versions=versions,lock=lock,runner=sha(R/'play.py'),
              lane=lane,lane_code=sha(R/'resource_lane.py'))
    dest=R/'work'/kind
    persist(dest/'meta.json',meta)
    index=read(R/'cases.json')
    for s,t in enumerate(index):
        assert s==t['slot']
        p=dest/('%03d.json'%s)
        if p.is_file():
            old=read(p)
            assert old['slot']==s and old['id']==t['id'] and old['meta']==sha(dest/'meta.json')
            if kind=='cap_base':
                assert old['result']==t['control']
            continue
        rec=play(e,t,kind)
        rec.update(slot=s,id=t['id'],meta=sha(dest/'meta.json'))
        persist(p,rec)
    assert len(index)==328
    rows=[read(dest/('%03d.json'%i)) for i in range(len(index))]
    persist(R/(kind+'.json'),dict(meta=meta,rows=rows))
    print('verified',kind,len(index),sum(k['result']['nodes'] for k in rows),sha(R/(kind+'.json')))


if __name__=='__main__':
    capped(sys.argv[1])
