"""Factor tests on the 1024-channel player using compact state and Packed."""
def edit(s,old,new,n=1):
    assert s.count(old)==n,(old,s.count(old))
    return s.replace(old,new)

def jump(s):
    # Count every tactical move including the hash move, even an underpromotion.
    i=s.index('def score_moves(')
    j=s.index('@fixed(',i)
    f=edit(s[i:j],'    for i in range(n):','    tactical = 0\n    for i in range(n):')
    f=edit(f,'        m = mv[i]\n','        m = mv[i]\n        tactical += int((m & (F_CAPTURE | M_PROMO)) != 0)\n')
    s=s[:i]+f.rstrip()+'\n    return tactical\n\n\n'+s[j:]
    s=edit(s,'    score_moves(bd, mv, sc, n,','    tactical = score_moves(bd, mv, sc, n,')
    s=edit(s,'        if m == excluded:\n            continue\n','''        quiet = (m & (F_CAPTURE | M_PROMO)) == 0
        tactical -= int(not quiet)
        if m == excluded:
            continue
''')
    s=edit(s,'        is_quiet = not is_capture and (m & M_PROMO) == 0','        is_quiet = quiet')
    a=s.index('                if depth <= 8 and legal >= lmp_limit:')
    b=s.index('                if lmr_d <= 4',a)
    return s[:a]+'''                # All unpicked moves are quiet when tactical reaches zero.
                # These two tests cannot change before a move is searched.
                if ((depth <= 8 and legal >= lmp_limit) or
                        (not incheck and lmr_d <= 8 and static_eval + FUT_BASE + FUT_MULT * lmr_d <= alpha)):
                    if tactical == 0:
                        break
                    continue
'''+s[b:]

def arena(name,s):
    if name=='zengine.py':
        s=edit(s,'        self.w2 = ze.pack(self.w1, self.w2)\n','''        self.w2 = ze.pack(self.w1, self.w2)
        self._storage["w1"][:] = self.w1
        self._storage["w2"][:] = self.w2
        self.w1 = self._storage["w1"]
        self.w2 = self._storage["w2"]
        self.acc = self._storage["acc"]
        self.acc.fill(0)
''')
        i=s.index('    def load_nnue(')
        j=s.index('        self.acc = np.zeros(',i)
        s=s[:j]+s[s.index('\n',j)+1:]
        return edit(s,'self.mode,\n                                   self.acc, self.w1, self.w2, True, False)','self.mode, True, False)')
    assert name=='zsearch.py'
    s=edit(s,'# take short-lived typed views. Neural parameters can have different shapes.',
        '# take short-lived typed views, including those of the paired network.')
    s=edit(s,'    ("tt", np.int64, (2 * TT_SIZE,)),','''    ("tt", np.int64, (2 * TT_SIZE,)),
    ("acc", np.int32, (MAX_PLY + 2, 2, 1040)),
    ("w1", np.int16, (6145, 1024)),
    ("w2", np.int16, (8 * 1028,)),''')
    s=edit(s,'    state = work[0]\n','''    state = work[0]
    acc = state["acc"][:]
    w1 = state["w1"][:]
    w2 = state["w2"][:]
''',2)
    s=edit(s,'int64, int32[:, :, ::1], int16[:, ::1], int16[::1]','int64',2)
    return edit(s,'mode, acc, w1, w2','mode',6)

UPDATE="""# The two perspectives use the same 768 addresses before adding the region.
SWAP=np.array([((i+384)%768)^56 for i in range(768)],np.int32)
UNIT=np.zeros(13,np.int32)
for _p in range(1,13):
    _t=PIECE_TYPE[_p]
    if _t!=6:
        UNIT[_p]=PIECE_VAL[_p]+META_COUNT_UNIT+(META_MAJOR_UNIT if _t==4 or _t==5 else 0)

@fixed((int64, int64, int32, int32[:, :, ::1], int64, int16[:, ::1]))
def nn_commit(p,cap,m,acc,ply,w1):
    # Once legality is known, the source, destination and captured squares
    # suffice. Only promotions and captures can change material or phase.
    h=w1.shape[1]; child=ply+1
    fr=m&M_FROM; to=(m&M_TO)>>7; promo=(m&M_PROMO)>>14
    landing=promo+(6 if p>6 else 0) if promo else p
    src=(p-1)*64+SQ64[fr]
    dst=(landing-1)*64+SQ64[to]
    a=acc[ply,0,h+1]; b=acc[ply,1,h+1]
    if p==6: a=region(SQ64[to],(w1.shape[0]-1)//768)
    elif p==12: b=region(SQ64[to]^56,(w1.shape[0]-1)//768)
    acc[child,0,h]=0; acc[child,1,h]=0
    acc[child,0,h+1]=a; acc[child,1,h+1]=b
    acc[child,0,h+2]=int(a!=acc[ply,0,h+1])
    acc[child,1,h+2]=int(b!=acc[ply,1,h+1])
    a*=768; b*=768
    acc[child,0,h+4]=a+src; acc[child,1,h+4]=b+SWAP[src]
    mg=acc[ply,0,h+12]+MG[dst]-MG[src]
    eg=acc[ply,0,h+13]+EG[dst]-EG[src]
    phase=acc[ply,0,h+14]
    count=acc[ply,0,h+15]
    white=acc[ply,1,h+12]; black=acc[ply,1,h+13]
    if promo:
        phase+=PHASE[landing-1]-PHASE[p-1]
        if p<=6: white+=UNIT[landing]-UNIT[p]
        else: black+=UNIT[landing]-UNIT[p]
    if cap:
        target=to
        if m&F_EP: target=to-10 if p==1 else to+10
        victim=(cap-1)*64+SQ64[target]
        mg-=MG[victim]; eg-=EG[victim]
        phase-=PHASE[cap-1]; count-=1
        if cap<=6: white-=UNIT[cap]
        else: black-=UNIT[cap]
        acc[child,0,h+5]=a+victim; acc[child,1,h+5]=b+SWAP[victim]
        acc[child,0,h+6]=a+dst; acc[child,1,h+6]=b+SWAP[dst]
        length=3
    else:
        acc[child,0,h+5]=a+dst; acc[child,1,h+5]=b+SWAP[dst]
        length=2
        if m&F_CASTLE:
            rf=fr+3 if to>fr else fr-4
            rt=fr+1 if to>fr else fr-1
            r0=(p-3)*64+SQ64[rf]; r1=(p-3)*64+SQ64[rt]
            mg+=MG[r1]-MG[r0]; eg+=EG[r1]-EG[r0]
            acc[child,0,h+6]=a+r0; acc[child,1,h+6]=b+SWAP[r0]
            acc[child,0,h+7]=a+r1; acc[child,1,h+7]=b+SWAP[r1]
            length=4
    acc[child,0,h+3]=length; acc[child,1,h+3]=length
    acc[child,0,h+12]=mg; acc[child,0,h+13]=eg
    acc[child,0,h+14]=phase; acc[child,0,h+15]=count
    acc[child,1,h+12]=white; acc[child,1,h+13]=black

@fixed((int8[::1], int32[::1], int32, int32[:, :, ::1], int64, int16[:, ::1]))
def nn_push(bd,st,m,acc,ply,w1):
    # The external evaluator interface accepts a pre-move board.
    p=bd[m&M_FROM]; target=(m&M_TO)>>7
    if m&F_EP: target=target-10 if p==1 else target+10
    nn_commit(p,bd[target],m,acc,ply,w1)

@fixed((int32[:, :, ::1], int64, int64, int64, int16[:, ::1]))
def apply_deltas(acc,node,side,h,w1):
    dst=acc[node,side].view(np.int16); src=acc[node-1,side].view(np.int16)
    nd=acc[node,side,h+3]
    if not nd:
        for k in range(h): dst[k]=src[k]
        return
    f=w1[acc[node,side,h+4]]
    g=w1[acc[node,side,h+5]]
    if nd==2:
        # Ordinary move or non-capture promotion.
        for k in range(h): dst[k]=src[k]-f[k]+g[k]
    elif nd==3:
        # The captured piece precedes the landing piece, also for en passant.
        a=w1[acc[node,side,h+6]]
        for k in range(h): dst[k]=src[k]-f[k]-g[k]+a[k]
    else:
        # Castling stores successive king and rook moves.
        r=w1[acc[node,side,h+6]]
        a=w1[acc[node,side,h+7]]
        for k in range(h): dst[k]=src[k]-f[k]+g[k]-r[k]+a[k]

"""

def late(name,s):
    if name=='zeval.py':
        i=s.rindex('@fixed(',0,s.index('def record_delta('))
        j=s.rindex('@fixed(',0,s.index('def ensure('))
        return s[:i]+UPDATE+s[j:]
    assert name=='zsearch.py'
    s=edit(s,'from zeval import evaluate_net, nn_push','from zeval import evaluate_net, nn_commit')
    old='''        if mode >= 1:
            nn_push(bd, st, m, acc, ply, w1)
        if not make_move(bd, st, undo, hs, m):
            continue
'''
    new='''        if not make_move(bd, st, undo, hs, m):
            continue
        if mode >= 1:
            nn_commit(p, undo[ply, 0], m, acc, ply, w1)
'''
    s=edit(s,old,new,2)
    i=s.index(new,s.index('def qsearch('))
    assert i<s.index('def negamax(')
    return s[:i]+'        p = bd[m & M_FROM]\n'+s[i:]

def tune(name,source,tag):
    s=source.decode('utf8').replace('\r\n','\n')
    active=tag.split('-')
    if 'arena' in active and name in ('zsearch.py','zengine.py'):
        s=arena(name,s)
    if 'jump' in active and name=='zsearch.py':
        s=jump(s)
    if 'late' in active and name in ('zsearch.py','zeval.py'):
        s=late(name,s)
    compile(s,name,'exec')
    return s.encode('utf8') if s!=source.decode('utf8').replace('\r\n','\n') else source
