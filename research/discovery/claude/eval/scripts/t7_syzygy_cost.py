import os,sys,time,random
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import chess, chess.syzygy
t=time.perf_counter(); TB=chess.syzygy.open_tablebase(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'tb')); print('open %.1f ms'%((time.perf_counter()-t)*1000))
def root_move(b):
    best=None
    for m in b.legal_moves:
        b.push(m)
        if b.is_checkmate(): b.pop(); return m
        w=-TB.probe_wdl(b); d=TB.probe_dtz(b)
        b.pop()
        # prefer win, then zeroing moves, then smallest |dtz|
        key=(w, 1 if b.is_zeroing(m) and w>0 else 0, -abs(d) if w>0 else abs(d))
        if best is None or key>best[0]: best=(key,m)
    return best[1]
fens=['8/8/8/8/2k5/Q2r4/K7/8 w - - 0 1','1k6/8/8/8/8/4P3/8/4K3 w - - 0 1','8/8/8/4k3/8/8/8/KBN5 w - - 0 1','8/8/3k4/8/8/2r5/8/K2Q4 w - - 0 1']
for fen in fens:
    b=chess.Board(fen)
    t=time.perf_counter(); m=root_move(b); t1=time.perf_counter()-t
    t=time.perf_counter(); 
    for _ in range(200): TB.probe_wdl(b)
    t2=(time.perf_counter()-t)/200
    print(f'{fen}: root TB move {m} in {t1*1000:.1f} ms (cold); single probe_wdl {t2*1e6:.0f} us')
