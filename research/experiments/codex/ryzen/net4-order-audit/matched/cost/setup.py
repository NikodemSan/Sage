from base import *
M=R.parent
def generate():
    src=(M.parent/'engines/audit/zsearch.py').read_text(encoding='utf8')
    a=src.index('    audit = len(sinfo)')
    b=src.index('    alpha_orig = alpha',a)
    src=src[:a]+src[b:]
    a=src.index('        if audit and quiet0')
    b=src.index('        # move-count',a)
    src=src[:a]+'''        if (i == 0 and len(sinfo)>12 and not is_root and not pv_node and not incheck and
            excluded==0 and 1<=depth<=5 and m!=tt_move and is_quiet):
            sinfo[12] += 1
            if len(sinfo)>16:
                for repeat_scan in range(len(sinfo)-16):
                    if not see_ge(bd,m,0,sbuf):
                        sinfo[13] += 1
                        p1 = -1
                        p2 = -1
                        for ai in range(1,min(4,n)):
                            sel = ai
                            high = -INF*100000
                            for ri in range(ai,n):
                                if sc[ri] > high:
                                    high = sc[ri]
                                    sel = ri
                            alt=mv[sel]
                            if alt & (F_CAPTURE|M_PROMO):
                                break
                            sinfo[14] += 1
                            if see_ge(bd,alt,0,sbuf):
                                sinfo[15] += 1
                                break
                            if ai==1:
                                p1=sel
                            elif ai==2:
                                p2=sel
                            else:
                                break
                            mv[sel],mv[ai]=mv[ai],mv[sel]
                            sc[sel],sc[ai]=sc[ai],sc[sel]
                        if p2>=0:
                            mv[p2],mv[2]=mv[2],mv[p2]
                            sc[p2],sc[2]=sc[2],sc[p2]
                        if p1>=0:
                            mv[p1],mv[1]=mv[1],mv[p1]
                            sc[p1],sc[1]=sc[1],sc[p1]
'''+src[b:]
    src=edit(src,'''        if is_quiet and m != tt_move:
            nq += 1''','')
    a=src.index('                    before = root_n0')
    b=src.index('                    bonus = min',a)
    src=src[:a]+src[b:]
    a=src.index('    if audit:')
    b=src.index('    if legal == 0:',a)
    return src[:a]+src[b:]
if __name__=='__main__':
    plan=read(M/'build.json')
    path=R/'engines'/'audit';path.mkdir(parents=True)
    files={}
    for f,h in plan['original'].items():
        dst=path/f
        dst.write_bytes(generate().encode() if f=='zsearch.py' else (M/'engines/audit'/f).read_bytes())
        files[f]=sha(dst)
    plan['engines']['audit']=files
    save(R/'build.json',plan)
