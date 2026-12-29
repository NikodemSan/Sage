"""Compile pairs of perspective-relative row offsets per occupied square."""
def change(s,a,b,count=1):
    assert s.count(a)==count,(a,s.count(a))
    return s.replace(a,b)

STATE="""# Low 12 bits are White, high 12 bits are Black, before adding king regions.
ROW_PAIR=np.empty((768,4),np.int32)
for _idx in range(768):
    _piece,_sq=divmod(_idx,64)
    for _flags in range(4):
        _white=_piece*192+_sq+(0,48,112,144)[_flags]
        _black=((_piece+6)%12)*192+(_sq^56)+(0,112,48,144)[_flags]
        ROW_PAIR[_idx,_flags]=_white+(_black<<12)

@njit(cache=False,inline='always')
def pawn_state(bd,t,ignore):
    # Bits are absolute colours. On the new destination the mover has left its source.
    white=((bd[t-9]==1) & (t-9!=ignore)) | ((bd[t-11]==1) & (t-11!=ignore))
    black=((bd[t+9]==7) & (t+9!=ignore)) | ((bd[t+11]==7) & (t+11!=ignore))
    return int(white)+2*int(black)

@njit(cache=False,inline='always')
def feature(p,sq,side,bucket,flags):
    if side==1:
        p=p+6 if p<=6 else p-6
        sq^=56
        flags=((flags&1)<<1)|(flags>>1)
    # A White pawn cannot cover ranks 1-2. Black cannot cover 7-8.
    # Ranges are 0..63, 64..111, 112..159 and 160..191.
    shift=0 if flags==0 else (48 if flags==1 else (112 if flags==2 else 144))
    return (bucket*12+p-1)*192+sq+shift

@fixed((int8[::1],int32[:, :, ::1],int64,int64,int64,int64,int64,int64,int64))
def switch_pawn(bd,acc,child,h,q,pawn,fr,to,capsq):
    # Removing or adding one pawn flips one bit unless the other pawn covers it.
    # For a legal pawn move the influence ranks of all switched pawns are distinct.
    direction=10 if pawn==1 else -10
    toggle=1 if pawn==1 else 2
    for step in (-1,1):
        t=q+direction+step
        pc=bd[t]
        if pc<=0 or t==fr or t==to or t==capsq or bd[q+2*step]==pawn:
            continue
        sq=SQ64[t]
        before=pawn_state(bd,t,-1)
        after=before^toggle
        idx=(pc-1)*64+sq
        old_rows=ROW_PAIR[idx,before]
        new_rows=ROW_PAIR[idx,after]
        count=acc[child,0,h+3]
        n=count>>3
        for side in range(2):
            base=acc[child,side,h+1]*2304
            old=base+((old_rows>>(12*side))&4095)
            new=base+((new_rows>>(12*side))&4095)
            acc[child,side,h+16+n]=(old<<15)|new
            acc[child,side,h+3]=count+8

"""

PUSH="""    record_delta(acc,child,h,p,SQ64[fr],-1,pawn_state(bd,fr,-1))
    capsq=to
    if m&F_EP:
        capsq=to-10 if p==1 else to+10
    captured=bd[capsq]
    to_flags=pawn_state(bd,to,fr)
    if captured:
        capture_flags=pawn_state(bd,capsq,-1) if p==1 or p==7 else to_flags
        record_delta(acc,child,h,captured,SQ64[capsq],-1,capture_flags)
    promoted=promo+(6 if p>6 else 0) if promo else p
    record_delta(acc,child,h,promoted,SQ64[to],1,to_flags)
    if m&F_CASTLE:
        rf=fr+3 if to>fr else fr-4; rt=fr+1 if to>fr else fr-1
        record_delta(acc,child,h,bd[rf],SQ64[rf],-1,pawn_state(bd,rf,-1))
        record_delta(acc,child,h,bd[rf],SQ64[rt],1,pawn_state(bd,rt,-1))
    # Finish the original move deltas before using the high bits of the count.
    if p==1 or p==7:
        switch_pawn(bd,acc,child,h,fr,p,fr,to,capsq)
        if not promo:
            switch_pawn(bd,acc,child,h,to,p,fr,to,capsq)
    if captured==1 or captured==7:
        switch_pawn(bd,acc,child,h,capsq,captured,fr,to,capsq)
"""

EXTRA="""        count=acc[node,side,h+3]>>3
        if count:
            dst=acc[node,side]VIEW
            for d in range(count):
                pair=acc[node,side,h+16+d]
                old=w1[pair>>15]
                new=w1[pair&32767]
                for k in range(h):
                    dst[k]=dst[k]-old[k]+new[k]
"""

RECORD="""    idx=(p-1)*64+sq
    pair=ROW_PAIR[idx,flags]
    n=acc[child,0,h+3]
    acc[child,0,h+4+n]=acc[child,0,h+1]*2304+(pair&4095)
    acc[child,1,h+4+n]=acc[child,1,h+1]*2304+(pair>>12)
    acc[child,0,h+3]=n+1
    acc[child,1,h+3]=n+1
"""

APPLY="""    nd=acc[node,side,h+3]&7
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

def modify(src,packed):
    assert packed
    if (name:=src.name)=='zengine.py':
        s=change(src.read_text(encoding='utf8'),'(6145,1024)','(18433,1024)')
        s=change(s,'self.w1.shape[1] + 16','self.w1.shape[1] + 32',2)
        s=change(s,'1024 paired network','1024 pawn-contact network')
    elif name=='zpaired.py':
        assert packed
        s=change(src.read_text(encoding='utf8'),'(6145, h)','(18433, h)')
    else:
        assert name=='zeval.py'
        s=src.read_text(encoding='utf8')
        i=s.index('@fixed((int64, int64, int64, int64))\ndef feature')
        s=s[:i]+STATE+s[s.index('@fixed(',i+1):]
        s=change(s,'row=w1[feature(p,sq,side,bucket)]','row=w1[feature(p,sq,side,bucket,pawn_state(bd,SQ120[sq],-1))]')
        s=change(s,'(w1.shape[0]-1)//768','(w1.shape[0]-1)//2304',2)
        s=change(s,'int64, int64))\ndef record_delta(acc,child,h,p,sq,sign):',
                 'int64, int64, int64))\ndef record_delta(acc,child,h,p,sq,sign,flags):')
        i=s.index('    for side in range(2):',s.index('def record_delta('))
        s=s[:i]+RECORD+s[s.index('    acc[child,0,h+12]+=',i):]
        i=s.index('    record_delta(acc,child,h,p,SQ64[fr],-1)')
        s=s[:i]+PUSH+'\n'+s[s.index('@fixed(',i):]
        i=s.index('    nd=acc[node,side,h+3]',s.index('def apply_deltas('))
        s=s[:i]+APPLY+s[s.index('@fixed(',i):]
        mark='        apply_deltas(acc,node,side,h,w1)\n'
        s=change(s,mark,mark+EXTRA.replace('VIEW','.view(np.int16)' if packed else ''))
    compile(s,name,'exec')
    return s.encode()
