"""Check the full patched agent against the earlier queen-rook examples."""
import hashlib, json, os, sys, time, types
from speed import HERE, ROOT, pin
from probe import versions
import chess
if __name__=='__main__':
    pin(0)
    for k in list(os.environ):
        if k.startswith(('NUMBA_','SAGE_')): del os.environ[k]
    os.environ['SAGE_NUMBA_CACHE']='0'
    sys.path[:0]=[str(ROOT),str(ROOT/'testing')]
    text=versions()[1]
    agent=types.ModuleType('candidate')
    agent.__file__=str(ROOT/'agent.py')
    start=time.perf_counter_ns()
    exec(compile(text,agent.__file__,'exec'),agent.__dict__)
    elapsed=time.perf_counter_ns()-start
    agent.print=lambda *args,**kwargs:None
    import check_sage65 as check
    assert check.settings_match()
    assert json.loads(json.dumps(list(check.traces(agent))))==json.loads(check.TRACES.read_bytes())['fixtures']
    print('24 fixtures. Agent execution seconds',elapsed/1e9,flush=True)
    tested=[]
    for r in json.loads((HERE/'prior.json').read_bytes()):
        start=time.perf_counter_ns()
        m=agent.get_move(r['fen'],3000)
        ns=time.perf_counter_ns()-start
        assert m==r['move'] and agent.ENGINE.last_info.get('tablebase')
        assert chess.Board(r['fen']).parse_uci(m)
        tested.append(ns)
        if r['flag']: print('Past flag',r['i'],ns,flush=True)
    print('full API',len(tested),sum(tested),max(tested))
    result=dict(source=hashlib.sha256(text.encode()).hexdigest(),weights=agent.WEIGHTS,import_ns=elapsed,
                traces=24,elapsed_ns=tested)
    (HERE/'api.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')
