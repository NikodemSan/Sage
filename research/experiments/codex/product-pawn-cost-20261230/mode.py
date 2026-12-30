"""Derive the combined evaluator from the tested pawn layout and apply the known compile options."""
import importlib.util

UPDATE="""UNIT=np.zeros(13,np.int32)
for _p in range(1,13):
    _t=PIECE_TYPE[_p]
    if _t!=6:
        UNIT[_p]=PIECE_VAL[_p]+META_COUNT_UNIT+(META_MAJOR_UNIT if _t==4 or _t==5 else 0)

@njit(cache=False,inline='always')
def set_rows(acc,child,k,a,b,idx,flags):
    pair=ROW_PAIR[idx,flags]
    acc[child,0,k]=a+(pair&4095)
    acc[child,1,k]=b+(pair>>12)

@fixed((int8[::1], int64, int64, int32, int32[:, :, ::1], int64, int16[:, ::1], int64))
def nn_commit(bd,p,cap,m,acc,ply,w1,post):
    # Search passes the legal child. The standalone API passes the parent.
    # Drop the landing square from the source mask and restore a captured
    # pawn's attack explicitly. This works identically on either board.
    h=w1.shape[1]; child=ply+1
    fr=m&M_FROM; to=(m&M_TO)>>7; promo=(m&M_PROMO)>>14
    landing=promo+(6 if p>6 else 0) if promo else p
    src=(p-1)*64+SQ64[fr]
    dst=(landing-1)*64+SQ64[to]
    target=to
    if m&F_EP: target=to-10 if p==1 else to+10
    start=pawn_state(bd,fr,to)
    delta=fr-target
    if cap==1 and (delta==9 or delta==11): start|=1
    elif cap==7 and (delta==-9 or delta==-11): start|=2
    finish=pawn_state(bd,to,fr)
    a=acc[ply,0,h+1]; b=acc[ply,1,h+1]
    if p==6: a=region(SQ64[to],(w1.shape[0]-1)//2304)
    elif p==12: b=region(SQ64[to]^56,(w1.shape[0]-1)//2304)
    acc[child,0,h]=0; acc[child,1,h]=0
    acc[child,0,h+1]=a; acc[child,1,h+1]=b
    acc[child,0,h+2]=int(a!=acc[ply,0,h+1])
    acc[child,1,h+2]=int(b!=acc[ply,1,h+1])
    a*=2304; b*=2304
    set_rows(acc,child,h+4,a,b,src,start)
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
        victim=(cap-1)*64+SQ64[target]
        mg-=MG[victim]; eg-=EG[victim]
        phase-=PHASE[cap-1]; count-=1
        if cap<=6: white-=UNIT[cap]
        else: black-=UNIT[cap]
        # A normal pawn capture covered its victim. In en passant neither
        # endpoint attacks the bypassed pawn square.
        flags=finish
        if m&F_EP: flags=pawn_state(bd,target,-1)
        elif p==1: flags|=1
        elif p==7: flags|=2
        set_rows(acc,child,h+5,a,b,victim,flags)
        set_rows(acc,child,h+6,a,b,dst,finish)
        length=3
    else:
        set_rows(acc,child,h+5,a,b,dst,finish)
        length=2
        if m&F_CASTLE:
            rf=fr+3 if to>fr else fr-4
            rt=fr+1 if to>fr else fr-1
            r0=(p-3)*64+SQ64[rf]; r1=(p-3)*64+SQ64[rt]
            mg+=MG[r1]-MG[r0]; eg+=EG[r1]-EG[r0]
            set_rows(acc,child,h+6,a,b,r0,pawn_state(bd,rf,-1))
            set_rows(acc,child,h+7,a,b,r1,pawn_state(bd,rt,-1))
            length=4
    acc[child,0,h+3]=length; acc[child,1,h+3]=length
    acc[child,0,h+12]=mg; acc[child,0,h+13]=eg
    acc[child,0,h+14]=phase; acc[child,0,h+15]=count
    acc[child,1,h+12]=white; acc[child,1,h+13]=black
    if p==1 or p==7:
        switch_pawn(bd,acc,child,h,fr,p,fr,to,target,post)
        if not promo: switch_pawn(bd,acc,child,h,to,p,fr,to,target,post)
    if cap==1 or cap==7:
        switch_pawn(bd,acc,child,h,target,cap,fr,to,target,post)

@fixed((int8[::1], int32[::1], int32, int32[:, :, ::1], int64, int16[:, ::1]))
def nn_push(bd,st,m,acc,ply,w1):
    p=bd[m&M_FROM]; target=(m&M_TO)>>7
    if m&F_EP: target=target-10 if p==1 else target+10
    nn_commit(bd,p,bd[target],m,acc,ply,w1,0)

"""

def edit(s,a,b,n=1):
    assert s.count(a)==n,a
    return s.replace(a,b)

def metadata(s):
    i=s.rindex('@fixed(',0,s.index('def record_delta('))
    j=s.rindex('@fixed(',0,s.index('def apply_deltas('))
    s=s[:i]+UPDATE+s[j:]
    s=edit(s,'int64))\ndef switch_pawn','int64,int64))\ndef switch_pawn')
    s=edit(s,'q,pawn,fr,to,capsq):','q,pawn,fr,to,capsq,post):')
    s=edit(s,'        before=pawn_state(bd,t,-1)','        before=pawn_state(bd,t,-1)^(toggle if post else 0)')
    return s

def module(p):
    spec=importlib.util.spec_from_file_location(p.parent.name,p)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def tune(tag,name,data,work,start):
    if tag in ('late','joined'):
        if name=='zeval.py':
            data=metadata(data.decode('utf8').replace('\r\n','\n')).encode('utf8')
        if name=='zsearch.py':
            s=module(work).tune(name,data,'late').decode('utf8')
            data=edit(s,'nn_commit(p, undo[ply, 0], m, acc, ply, w1)',
                           'nn_commit(bd, p, undo[ply, 0], m, acc, ply, w1, 1)',2).encode('utf8')
    if tag in ('both','joined') and name in ('zboard.py','zsearch.py','zeval.py'):
        data=module(start).tune(name,data,'both')
    if name.endswith('.py'):compile(data,name,'exec')
    return data
