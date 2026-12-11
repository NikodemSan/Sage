"""Partial-iteration move selection vs previous completed iteration, with deterministic node-limit stops."""
import sys, random
from common import *
import chess
E, zengine, zs, zb, ze = load(sys.argv[1])
random.seed(7)
fens=list(BENCH[:7])
while len(fens)<24:
    b=chess.Board(random.choice(BENCH[:7]))
    for k in range(random.randint(4,16)):
        ms=list(b.legal_moves)
        if not ms: break
        b.push(random.choice(ms))
    if not b.is_game_over() and b.legal_moves.count()>1: fens.append(b.fen())
D=int(sys.argv[2]) if len(sys.argv)>2 else 10
def run(fen, limit, depth):
    E.new_game(); E.tinfo[1]=limit
    mv,sc,d = E.search(fen,1e9,1e9,max_depth=depth, allow_rescue=False)
    info=E.last_info; E.tinfo[1]=0
    return mv,sc,d,info
def ref_score(fen, mv, depth):
    b=chess.Board(fen); b.push_uci(mv)
    if b.is_checkmate(): return 30000
    if b.is_game_over(): return 0
    E.new_game(); E.tinfo[1]=0
    _,sc,_=E.search(b.fen(),1e9,1e9,max_depth=depth, allow_rescue=False)
    return -sc
stats=dict(runs=0,partial=0,diff=0,worse=0,better=0,same=0)
for fen in fens:
    mv,sc,d,info = run(fen,0,D)
    its=info['iterations']
    if len(its)<D: continue
    nprev=its[D-2]['nodes']; nfull=its[D-1]['nodes']
    for frac in (0.1,0.25,0.4,0.55,0.7,0.85,0.95):
        L=int(nprev+(nfull-nprev)*frac)
        pm,ps,pd,pinfo=run(fen,L,D)
        stats['runs']+=1
        if not pinfo['partial_iteration_used']: continue
        stats['partial']+=1
        prevmove=pinfo['iterations'][-1]['move']
        if pm==prevmove: continue
        stats['diff']+=1
        a=ref_score(fen,pm,D+2); b_=ref_score(fen,prevmove,D+2)
        tag='same'
        if a < b_-30: tag='worse'
        elif a > b_+30: tag='better'
        stats[tag]+=1
        print(f'{tag:6s} {fen} limit={L} partial={pm}({ps}) prev_completed={prevmove}({pinfo["iterations"][-1]["score_cp"]}) ref d{D+2}: partial={a} prev={b_}', flush=True)
print(stats)
