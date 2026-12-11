"""Deterministic: attacker at fixed depth D, defender at fixed depth 6; report outcome."""
import sys
from common import *
import chess
from randpos import rand_pos
import random
E, zengine, zs, zb, ze = load(None)
Dfd = zengine.Engine(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'weights.npz'))
def play(fen, D, verbose=False):
    b=chess.Board(fen); E.new_game(); Dfd.new_game(); log=[]
    while not (b.is_game_over() or b.is_repetition(3) or b.halfmove_clock>=100) and b.ply()<200:
        if b.turn:
            mv,sc,d=E.search(b.fen(),1e9,1e9,max_depth=D); E.push_own_move(E.last_move)
            log.append(f'{mv}({sc},ar={int(E.last_info["anti_repeat"]["triggered"])}{int(E.last_info["anti_repeat"]["accepted"])})')
        else:
            mv,_,_=Dfd.search(b.fen(),1e9,1e9,max_depth=6); Dfd.push_own_move(Dfd.last_move); log.append(mv)
        b.push_uci(mv)
    r='MATE' if b.is_checkmate() else ('DRAW:3FOLD' if b.is_repetition(3) else ('DRAW:50' if b.halfmove_clock>=100 else 'DRAW:other'))
    return r, (b.ply()+1)//2, log
rng=random.Random(11)
fens=['8/4k3/8/3Q4/3K4/8/8/8 w - - 0 1']+[rand_pos(rng,('Q',),(),side=True).fen() for _ in range(int(sys.argv[2]))]
for D in [int(x) for x in sys.argv[1].split(',')]:
    out=[]
    for f in fens:
        r,m,log=play(f,D)
        out.append(m if r=='MATE' else r)
        if r!='MATE': print(f'  D={D} FAIL {f} {r} after {m} moves: {" ".join(log[-12:])}', flush=True)
    print(f'D={D}: {out}', flush=True)
