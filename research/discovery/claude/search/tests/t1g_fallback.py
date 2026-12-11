"""Quality of the time_left_ms<100 fallback (first python-chess legal move) vs a 10 ms search."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent, chess
from common import BENCH
E=agent.ENGINE
def score_after(fen, mv, d=10):
    b=chess.Board(fen); b.push_uci(mv)
    if b.is_checkmate(): return 30000
    E.new_game(); _,s,_=E.search(b.fen(),1e9,1e9,max_depth=d,allow_rescue=False); return -s
for f in BENCH[:7]:
    E.new_game(); fb=agent.get_move(f,99)
    E.new_game(); t=time.perf_counter(); qm=agent.get_move(f,100); w=(time.perf_counter()-t)*1000
    print(f'{f[:45]:45s} fallback={fb} (d10 score {score_after(f,fb):6d})   100ms-clock search={qm} in {w:.1f}ms (d10 score {score_after(f,qm):6d})', flush=True)
