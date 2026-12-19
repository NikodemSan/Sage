        obs = 0
        if (len(sinfo)>32 and sinfo[13] and stage==0 and not is_root and not pv_node and excluded==0
                and not incheck and not gives_check and is_quiet and 4<=depth<=8 and abs(alpha)<=600):
            sinfo[14]+=1
            z = key ^ (np.int64(m)*0x632be59b) ^ (np.int64(root_n0)*0x7f4a7c15)
            z ^= z>>29
            z *= 0x45d9f3b
            z ^= z>>25
            if (z&15)==0:
                obs = 32+STRIDE*sinfo[15]
                if obs+STRIDE>len(sinfo):
                    raise ValueError('example storage overflow')
                sinfo[15]+=1
                sinfo[obs]=key
                sinfo[obs+1]=root_n0
                sinfo[obs+2]=ply
                sinfo[obs+3]=m
                sinfo[obs+4]=depth
                sinfo[obs+5]=new_depth
                sinfo[obs+6]=red
                sinfo[obs+7]=legal
                sinfo[obs+8]=hscore
                sinfo[obs+9]=move_score
                sinfo[obs+10]=cut_node
                sinfo[obs+11]=improving
                sinfo[obs+12]=tt_noisy
                sinfo[obs+13]=tt_depth
                sinfo[obs+14]=alpha
                sinfo[obs+15]=ss[row,SS_EVAL]
                sinfo[obs+16]=static_eval
                sinfo[obs+17]=best
                sinfo[obs+18]=hs[st[ST_HISTLEN]+ply+1]
                sinfo[obs+19]=acc[ply,0,w1.shape[1]+15]
                sinfo[obs+20]=ss[row,SS_DEXT]
                for level in range(5):
                    dest=obs+32+6*level
                    if level>=1 and (not sinfo[obs+21] or sinfo[obs+37]):
                        continue
                    if (level==1 and new_depth-red<=1) or (level==2 and red<=1):
                        continue
                    info2=sinfo[:32].copy()
                    info2[12:]=0
                    info2[SI_NODES]=0
                    info2[12]=1000000
                    if level<=2:
                        info2[16]=ply+1
                        info2[17]=-1 if level==1 else (1 if level==2 else 0)
                    bb=bd.copy()
                    bs=st.copy()
                    bu=undo.copy()
                    bh=hs.copy()
                    ba=acc.copy()
                    bm=mvbuf.copy()
                    bc=scbuf.copy()
                    bk=killers.copy()
                    bt=history.copy()
                    bn=cont.copy()
                    bch=caphist.copy()
                    bco=counter.copy()
                    bss=ss.copy()
                    bsb=sbuf.copy()
                    bcr=corr.copy()
                    tt[JBASE]=1
                    for attempt in range(2):
                        dd=new_depth
                        xcut=not cut_node
                        if level>=3:
                            dd+=level-2
                        elif attempt==0:
                            dd-=red
                            xcut=yes
                        val=-negamax(bb,bs,bu,bh,bm,bc,dd,-alpha-1,-alpha,info2,tinfo,
                           tt,bk,bt,bn,bch,bco,bss,bsb,bcr,mode,tbl_mg,tbl_eg,ba,w1,w2,b2,yes,xcut)
                        if attempt==0:
                            sinfo[dest]=1
                            sinfo[dest+1]=val
                            sinfo[dest+2]=info2[SI_NODES]
                        sinfo[dest+3]=val
                        sinfo[dest+4]=info2[SI_NODES]
                        sinfo[dest+5]=info2[SI_STOP]
                        if level>=3 or val<=alpha or info2[SI_STOP]:
                            break
                        info2[16]=0
                    while tt[JBASE]>1:
                        tt[JBASE]-=3
                        jj=JBASE+tt[JBASE]
                        ix=tt[jj]
                        tt[ix]=tt[jj+1]
                        tt[ix+1]=tt[jj+2]
                    tt[JBASE]=0
                    if level==0:
                        for qi in range(6):
                            sinfo[obs+21+qi]=info2[18+qi]
                    if level in (1,2):
                        for qi in range(6):
                            if sinfo[obs+21+qi]!=info2[18+qi]:
                                raise ValueError('feature drift on sibling')

