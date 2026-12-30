"""Release search on the saved histories. Reuse only the cache created by cold.py."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R, ARMS, read, verify, sha, LIVE, HISTORIES
import time
import os


def load(kind):
    assert kind in ARMS and 'zengine' not in sys.modules
    lock=verify([kind])
    tag='cold-'+kind+'-'+str(sys.version_info.minor)
    folder=R/'staging'/tag
    cold=read(R/(tag+'.json'))
    assert cold['input']==lock and cold['script']==sha(R/'cold.py')
    for n,h in read(R/'inputs.json')['engines'][kind].items():
        assert cold['files'][n]==h==sha(folder/n)
    assert (folder/'numba').is_dir()
    os.environ['NUMBA_CACHE_DIR']=str(folder/'numba')
    sys.path.insert(0,str(folder))
    import zengine,zboard,zsearch,zeval,numpy,chess,numba,llvmlite
    for module in (zengine,zboard,zsearch,zeval):
        assert Path(module.__file__).resolve().parent==folder
    if 'zpaired.py' in cold['files']:
        import zpaired
        assert Path(zpaired.__file__).resolve().parent==folder and zpaired.AVX2
    assert hasattr(zsearch,'WORK_DTYPE')==('zpaired.py' in cold['files'])
    assert zsearch.TT_BITS==23 and zsearch.FAST_LEGAL and zsearch.CORRECTIONS
    e=zengine.Engine(str(folder/'weights.npz'))
    assert e.mode==1 and e.tt.nbytes==128*1024**2
    versions=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
                  chess=chess.__version__,llvmlite=llvmlite.__version__)
    assert cold['environment']==versions
    return e, versions


def cases():
    assert sha(LIVE/'cases.json')==HISTORIES
    items=read(LIVE/'cases.json')
    assert [r['slot'] for r in items]==list(range(328))
    return items


def clean(move,score,depth,info):
    return dict(move=move,score_cp=int(score),depth=int(depth),stats=info['stats'],
        partial=bool(info['partial_iteration_used']),nodes=info['stats']['nodes'],
        iterations=[{k:v for k,v in it.items() if k!='ms'} for it in info['iterations']])


def play(e,t):
    import chess, zboard as zb, zsearch as zs
    e.new_game()
    for n in 'sinfo tinfo mvbuf scbuf ss killers acc sbuf'.split():
        if n=='sbuf' and not hasattr(e,n):
            assert 'sbuf' not in e._storage.dtype.names
            continue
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
    move,score,depth=e.search(fen,1000000,1000000,max_depth=14,allow_rescue=False)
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
    assert not rec['stats']['stop'] and (depth==14 or abs(score)>zs.MATE_BOUND)
    assert not rec['partial']
    return dict(result=rec,wall_ns=wall,cpu_ns=cpu)
