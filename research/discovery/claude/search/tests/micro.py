"""Per-call cost of components in isolation (njit loops)."""
import sys, time, random
from common import *
import numpy as np, chess
from numba import njit
E, zengine, zs, zb, ze = load(None)
random.seed(1)
fens=[]
for f in BENCH:
    for g in range(60):
        b=chess.Board(f)
        for k in range(random.randint(0,30)):
            ms=list(b.legal_moves)
            if not ms or b.is_game_over(): break
            b.push(random.choice(ms))
        if not b.is_game_over(): fens.append(b.fen())
print(len(fens),'positions')
bd,st,undo,hs = E.bd,E.st,E.undo,E.hs
buf=np.zeros(256,np.int32); buf2=np.zeros(256,np.int32); sc=np.zeros(256,np.int32)
REP=200
@njit
def t_haslegal(bd,st,undo,hs,buf,rep):
    c=0
    for r in range(rep):
        if zs.has_legal_move(bd,st,undo,hs,buf): c+=1
    return c
@njit
def t_gen(bd,st,buf,rep,caps):
    c=0
    for r in range(rep): c+=zb.gen_moves(bd,st,buf,caps)
    return c
@njit
def t_genlegal(bd,st,undo,hs,buf,rep):
    c=0
    for r in range(rep):
        n=zb.gen_moves(bd,st,buf,False)
        for i in range(n):
            if zb.make_move(bd,st,undo,hs,buf[i]):
                zb.unmake_move(bd,st,undo,buf[i]); c+=1
    return c
@njit
def t_eval0(bd,st,mode,tm,te,acc,w1,w2,b2,rep):
    c=0
    for r in range(rep): c+=ze.evaluate(bd,st,mode,tm,te,acc,0,w1,w2,b2)
    return c
@njit
def t_eval_child(bd,st,undo,hs,buf,mode,tm,te,acc,w1,w2,b2,rep,do_eval):
    # per legal move: nn_push, make, (evaluate at ply1), unmake ; returns #moves
    c=0
    n=zb.gen_moves(bd,st,buf,False)
    for r in range(rep):
        for i in range(n):
            m=buf[i]
            ze.nn_push(bd,st,m,acc,0,w1)
            if zb.make_move(bd,st,undo,hs,m):
                if do_eval: ze.evaluate(bd,st,mode,tm,te,acc,1,w1,w2,b2)
                c+=1
                zb.unmake_move(bd,st,undo,m)
    return c
@njit
def t_dead(bd,acc,w1,rep):
    c=0
    for r in range(rep):
        if zs.common_dead_material(bd,acc,0,w1): c+=1
    return c
@njit
def t_rep(hs,hl,half,rep):
    c=0
    for r in range(rep):
        if zs.is_repetition(hs,hl,0,half): c+=1
    return c
@njit
def t_score(bd,st,mv,sc,n,killers,history,rep):
    for r in range(rep): zs.score_moves(bd,st,mv,sc,n,0,killers,history,1)
    return 0
def run(name, fn):
    tt=0; calls=0
    for f in fens:
        E.set_position(f); E.st[zb.ST_PLY]=0
        t=time.perf_counter(); k=fn(); tt+=time.perf_counter()-t; calls+=k
    return tt, calls
# warm
E.set_position(fens[0]); 
for k in range(2):
    res={}
    res['has_legal_move']=run('',lambda: (t_haslegal(bd,st,undo,hs,buf,REP),REP)[1])
    res['gen_moves(all)']=run('',lambda: (t_gen(bd,st,buf,REP,False),REP)[1])
    res['gen_moves(caps)']=run('',lambda: (t_gen(bd,st,buf,REP,True),REP)[1])
    res['gen+full legality']=run('',lambda: (t_genlegal(bd,st,undo,hs,buf,REP),REP)[1])
    res['evaluate ply0 (acc fresh)']=run('',lambda: (t_eval0(bd,st,E.mode,E.tbl_mg,E.tbl_eg,E.acc,E.w1,E.w2,E.b2,REP),REP)[1])
    res['push+make+unmake (per move)']=run('',lambda: t_eval_child(bd,st,undo,hs,buf,E.mode,E.tbl_mg,E.tbl_eg,E.acc,E.w1,E.w2,E.b2,20,False))
    res['push+make+EVAL+unmake (per move)']=run('',lambda: t_eval_child(bd,st,undo,hs,buf,E.mode,E.tbl_mg,E.tbl_eg,E.acc,E.w1,E.w2,E.b2,20,True))
    res['common_dead_material']=run('',lambda: (t_dead(bd,E.acc,E.w1,REP),REP)[1])
    res['is_repetition(hl~1)']=run('',lambda: (t_rep(hs,int(st[zb.ST_HISTLEN]),int(st[zb.ST_HALF]),REP),REP)[1])
    def sm():
        n=zb.gen_moves(bd,st,buf2,False); t_score(bd,st,buf2,sc,n,E.killers,E.history,REP); return REP
    res['score_moves (whole list)']=run('',sm)
for k,(t,c) in res.items(): print(f'{k:36s} {t/c*1e9:8.1f} ns/call')
@njit
def t_att(bd,st,rep):
    c=0
    for r in range(rep):
        k=st[4] if st[0]==0 else st[5]
        if zb.attacked(bd,k,st[0]^1): c+=1
    return c
@njit
def t_seemoves(bd,st,buf,rep):
    c=0
    n=zb.gen_moves(bd,st,buf,True)
    for r in range(rep):
        for i in range(n): c+=zs.see_capture(bd,st,buf[i])
    return n*rep
for _k in range(2):
  res2={}
  res2['attacked(king)']=run('',lambda:(t_att(bd,st,REP),REP)[1])
  res2['see_capture (per capture)']=run('',lambda:t_seemoves(bd,st,buf,REP))
for k,(t,c) in res2.items(): print(f'{k:36s} {t/max(c,1)*1e9:8.1f} ns/call')
