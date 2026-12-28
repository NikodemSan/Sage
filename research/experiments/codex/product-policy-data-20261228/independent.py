"""Small scalar reference using python-chess, deliberately independent of geometry.py."""
import chess
import numpy as np

def unit(piece):
    return (0,1,2,2,3,4,5)[piece.piece_type]

def verify(fen,uci,menu,row):
    b=chess.Board(fen)
    side=b.turn
    flip=0 if side else 56
    assert b.is_valid() and not b.is_check()
    answer=b.parse_uci(uci)
    def code(m):
        return m.from_square+64*m.to_square
    quiet=[m for m in b.legal_moves if not b.is_capture(m) and not m.promotion]
    ids=[int(m) for m in menu if m]
    assert answer in quiet
    if len(quiet)>64:
        assert not ids
        return
    assert ids[0]==code(answer) and sorted(ids)==sorted(map(code,quiet))
    assert len(set(ids))==len(ids)
    def risk(c,s,p,support):
        attack=b.attackers(not c,s)
        if not attack:return 0 if support else 1
        if not support:return 5
        lowest=min(unit(b.piece_at(z)) for z in attack)
        return 2 if lowest>unit(p) else 3 if lowest==unit(p) else 4
    expected=[]
    for s in sorted(b.piece_map()):
        p=b.piece_at(s)
        danger=risk(p.color,s,p,bool(b.attackers(p.color,s)))
        expected.append((p.piece_type-1+6*(p.color!=side))*64+(s^flip)+768*(danger>=4))
    assert expected+[1536]*(32-len(expected))==row.view('<i2')[:32].tolist()
    actions=[]
    for ident in ids:
        fr,to=ident%64,ident//64
        p=b.piece_at(fr)
        src=risk(side,fr,p,bool(b.attackers(side,fr)))
        dst=risk(side,to,p,bool(set(b.attackers(side,to))-{fr}))
        c=b.copy(stack=False)
        c.remove_piece_at(fr)
        c.set_piece_at(to,p)
        threat=protect=0
        for z in c.attacks(to):
            target=c.piece_at(z)
            if not target:continue
            v=unit(target)
            if target.color==side:
                if v<5 and b.is_attacked_by(not side,z):
                    protect=max(protect,1 if b.is_attacked_by(side,z) else 2)
            elif v==5:threat=6
            elif not b.is_attacked_by(not side,z):
                threat=max(threat,5 if v>1 else 4)
            else:threat=max(threat,3 if v>unit(p) else 2 if v==unit(p) else 1)
        k=p.piece_type-1
        cat=k*756+src*126+dst*21+threat*3+protect
        actions.append(cat*32768+k*4096+(fr^flip)*64+(to^flip))
    assert actions+[0]*(64-len(actions))==row[16:].tolist()
