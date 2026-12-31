"""Compare both tablebase functions with the actual recorded choice."""
import difflib, gzip, json, random, statistics, time
import chess, chess.syzygy
from speed import HERE, ROOT, change, pin

def versions():
    stock=(ROOT/'agent.py').read_text('utf8')
    anchor='def tb_root_move(board):'
    s=change(stock,anchor,(HERE/'fast.py').read_text('utf8').rstrip()+'\n\n\n'+anchor)
    s=change(s,'        best = None','''        fast = tb_witness(board)
        if fast is not None:
            return fast
        best = None''')
    s=change(s,'                    dtz = -TB.probe_dtz(board) if wdl != 0 else 0','''                    if best_key is not None and wdl < best_key[0]:
                        continue
                    dtz = -TB.probe_dtz(board) if wdl != 0 else 0''')
    (HERE/'tablebase.patch').write_text(''.join(difflib.unified_diff(stock.splitlines(True),
        s.splitlines(True),'a/agent.py','b/agent.py')),encoding='utf8',newline='\n')
    return stock,s

def load(text,tb):
    start=text.index('def tb_')
    part=text[start:text.index('\nprint(',start)]
    env=dict(TB=tb,TB_MAX_PIECES=4,chess=chess)
    exec(compile(part,'agent.py','exec'),env)
    return env['tb_root_move']

def run():
    pin(0)
    rng=random.Random(6504)
    rows=json.loads(gzip.decompress((HERE/'calls.json.gz').read_bytes()))
    rng.shuffle(rows)
    records=[]
    with chess.syzygy.open_tablebase(str(ROOT/'syzygy')) as tb:
        funcs=[load(t,tb) for t in versions()]
        for idx,w,ply,fen,original,us,flag in rows:
            board=chess.Board(fen)
            times=[None,None]
            moves=[None,None]
            for j in rng.sample([0,1],2):
                start=time.perf_counter_ns()
                moves[j]=funcs[j](board)
                times[j]=time.perf_counter_ns()-start
                assert not board.move_stack and board.fen()==fen
            assert moves[0]==original and moves[1] in [m.uci() for m in board.legal_moves],(moves,original,fen)
            if moves[0]!=moves[1]:
                print('Difference',idx,fen,original,moves[1],flush=True)
            if flag: print('Flag',idx,fen,times,flush=True)
            records.append([idx,w,ply,*moves,*times])
    for j in (5,6):
        ns=sorted(r[j] for r in records)
        print(len(ns),sum(ns)/1e9,statistics.median(ns),ns[int(.95*len(ns))],max(ns),flush=True)
    (HERE/'probe.json.gz').write_bytes(gzip.compress(json.dumps(records).encode(),mtime=0))
    assert all(r[3]==r[4] for r in records)
if __name__=='__main__': run()
