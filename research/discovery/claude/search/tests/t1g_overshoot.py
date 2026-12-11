import sys, time, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
t=time.perf_counter()
import agent, zengine, zsearch
print('agent import', round(time.perf_counter()-t,2),'s', flush=True)
from common import BENCH
import chess, statistics
fens = BENCH[:7] + ['r1b2rk1/2q1b1pp/p2ppn2/1p6/3QP3/1BN1B3/PPP3PP/R4RK1 w - - 0 1',
 '2kr3r/pp1q1ppp/5n2/1Nb5/2Pp1B2/7Q/P4PPP/1R3RK1 w - - 0 1','r1bqk2r/pp2bppp/2p5/3pP3/P2Q1P2/2N1B3/1PP3PP/R4RK1 b kq - 0 1']
for clock, reps in ((100,1),(101,2),(150,2),(300,2),(1000,2),(3000,1),(3200,1),(5000,1),(20000,1)):
    over=[]; el=[]
    for r in range(reps):
        for f in fens:
            agent.ENGINE.new_game()
            t0=time.perf_counter(); mv=agent.get_move(f, clock); w=(time.perf_counter()-t0)*1000
            hard=agent.ENGINE.last_info.get('hard_ms', 0) or 0
            el.append(w); over.append(w-hard)
    s,h=zengine.budget(clock,500,0)
    print(f'clock={clock:6d} soft={s:7.1f} hard={h:7.1f} wall: mean={statistics.mean(el):7.1f} max={max(el):7.1f}ms  max(wall-hard)={max(over):6.1f}ms  max wall/clock={max(el)/clock*100:5.1f}%', flush=True)
