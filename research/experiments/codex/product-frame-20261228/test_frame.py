"""Check views, isolation and the original optional no-network mode."""
def check(e):
    import numpy as np,zboard as zb,zengine,zsearch,chess
    views={}
    for key in zsearch.WORK_DTYPE.names:
        a=getattr(e,key)
        t=zsearch.WORK_DTYPE[key]
        assert a.shape==t.shape and a.dtype==t.base
        assert a.flags.aligned and a.flags.c_contiguous and a.flags.writeable
        assert np.shares_memory(a,e._work)
        assert not any(np.shares_memory(a,b) for b in views.values())
        views[key]=a
    e.bd,e.st,e.undo,e.hs=zb.new_state()
    for k in ['bd','st','undo','hs']:
        assert np.shares_memory(getattr(e,k),views[k])
    other=zengine.Engine()
    assert not np.shares_memory(other._work,e._work)
    other.tt[3]=2
    assert not e.tt[3]
    assert other.mode==0
    move,score,depth=other.search(chess.STARTING_FEN,100000,100000,max_depth=4)[:3]
    assert chess.Board().parse_uci(move) and depth==4
    return dict(fields=len(views),storage=e._work.nbytes,dummy=[move,int(score),int(depth)])
