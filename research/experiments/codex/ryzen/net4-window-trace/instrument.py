from capture import *
import re
columns='parent ply key type depth alpha beta cut move stage rank red n0 n1 result reason ttmove ttd tts flag static best end'.split()
reasons=['stop/draw','tt','rfp','null','verified','singular','stand','moves','mate','alpha','q','eval','draw']
def inject(txt):
    txt=one(txt,'                sinfo[slot + 24] = move_score','''                sinfo[slot + 24] = move_score
                if probe and sinfo[73]:
                    sinfo[74] = 1
                    return 0''')
    txt=one(txt,'            if active and is_root and sinfo[70] == 1 and not sinfo[SI_STOP]:','''            if sinfo[74]:
                return 0
            if active and is_root and sinfo[70] == 1 and not sinfo[SI_STOP]:''')
    a,q=txt.split('def qsearch(')
    q,n=q.split('def negamax(')
    n,tail=n.split('def find_pv(')
    def log(s,isq):
        st=s.index('    sinfo[SI_NODES] += 1') if isq else s.index('    ply = st[ST_PLY]')
        entry='''    tr = 0
    action = 0
    if sinfo[78] > 0:
        seq = sinfo[79]
        sinfo[79] += 1
        if seq+1 == sinfo[81]:
            action = sinfo[84]
            sinfo[90] += 1
            if action == 1 or action == 7:
                alpha = sinfo[82]
                beta = sinfo[83]
            ADJUST
        if seq < sinfo[78]:
            tr = 25000 + seq*23
            sinfo[tr] = sinfo[80]
            sinfo[80] = seq
            sinfo[tr+1] = st[ST_PLY]
            sinfo[tr+2] = hs[st[ST_HISTLEN]+st[ST_PLY]]
            sinfo[tr+3] = TYPE
            sinfo[tr+4] = DEPTH
            sinfo[tr+5] = alpha
            sinfo[tr+6] = beta
            sinfo[tr+7] = CUT
            sinfo[tr+8] = sinfo[85]
            sinfo[tr+9] = sinfo[86]
            sinfo[tr+10] = sinfo[87]
            sinfo[tr+11] = sinfo[88]
            sinfo[tr+12] = sinfo[SI_NODES]
'''.replace('TYPE',str(int(isq))).replace('DEPTH','0' if isq else 'depth').replace('CUT','0' if isq else 'cut_node').replace('ADJUST','pass' if isq else 'if action == 8:\n                depth = sinfo[82]')
        s=s[:st]+entry+s[st:]
        s=s.replace('    pv_node = beta - alpha > 1','    pv_node = beta - alpha > 1 if action != 7 else sinfo[89] != 0')
        match='        if not pv_node:\n' if isq else '        if not pv_node and tt_depth >= depth:\n'
        s=one(s,match,'''        if tr:
            sinfo[tr+16] = tt_move
            sinfo[tr+17] = int((data >> 37) & 255)
            sinfo[tr+18] = tt_score
            sinfo[tr+19] = tt_flag
'''+match.replace('if not pv_node','if action != 2 and not pv_node'))
        if isq:
            s=one(s,'        if stand >= beta:', '        if tr:\n            sinfo[tr+20] = stand\n        if stand >= beta and action != 3:')
            s=one(s,'        score = -qsearch(','''        sinfo[85] = m
        sinfo[86] = 6
        sinfo[87] = legal
        sinfo[88] = 0
        score = -qsearch(''')
        else:
            s=one(s,'    improving = False','    if tr:\n        sinfo[tr+20] = static_eval\n    improving = False')
            s=one(s,'        if depth <= RFP_DEPTH','        if action != 3 and depth <= RFP_DEPTH')
            s=one(s,'        do_null = (can_null','        do_null = (action != 4 and can_null')
            s=one(s,'    se_ok = (not is_root','    se_ok = (action != 5 and not is_root')
            s=one(s,'    if tt_move == 0 and depth >= IIR_DEPTH','    if action != 6 and tt_move == 0 and depth >= IIR_DEPTH')
            s=one(s,'        v = negamax(','''        sinfo[85] = 0
        sinfo[86] = 2+aux
        sinfo[87] = 0
        sinfo[88] = 0
        v = negamax(''')
            s=one(s,'        return qsearch(','''        sinfo[85] = 0
        sinfo[86] = 7
        sinfo[87] = 0
        sinfo[88] = 0
        return qsearch(''')
            s=one(s,'            score = -negamax(','''            sinfo[85] = m
            sinfo[86] = stage
            sinfo[87] = legal
            sinfo[88] = red
            score = -negamax(''')
        s=one(s,'        if score > best:\n            best = score','        if score > best:\n            if tr:\n                sinfo[tr+21] = m\n            best = score')
        def replace_return(m):
            tabs,expr=m.groups()
            code={'0':0,'tt_score':1,'static_eval':2,'v':3,'null_score':4,'se_beta':5,'stand':6,'best':7,'-MATE + ply':8,'alpha':9}.get(expr)
            if code is None:code=10 if expr.startswith('qsearch') else 11 if expr.startswith('evaluate') else 12
            return ('\n'+tabs).join(['rv = '+expr,'if tr:','    sinfo[tr+13] = sinfo[SI_NODES]','    sinfo[tr+14] = rv','    sinfo[tr+15] = '+str(code),'    sinfo[tr+22] = sinfo[79]','    sinfo[80] = sinfo[tr]','return rv']).join([tabs,''])
        s=re.sub(r'^( +)return (qsearch\([^\n]+\n[^\n]+|[^\n]+)$',replace_return,s,flags=re.M)
        return s
    return a+'def qsearch('+log(q,True)+'def negamax('+log(n,False)+'def find_pv('+tail
def engine(arm,lane):
    import ctypes
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*lane)))
    path=W/'engines'/arm
    assert all(sha(path/k)==v for k,v in read(W/'build.json')['packages'][arm].items())
    os.environ.update(SAGE_NUMBA_CACHE='1',NUMBA_CACHE_DIR=str(W/'cache'/arm),NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    sys.path.insert(0,str(path))
    import zsearch
    return zsearch
if __name__=='__main__':
    if len(sys.argv)>1:engine(sys.argv[1],int(sys.argv[2]))
    else:
        pk={}
        for arm,files in read(P/'child-build.json')['packages'].items():
            dest=W/'engines'/arm;dest.mkdir(parents=True,exist_ok=True)
            for n,d in files.items():
                src=P/'child'/arm/n
                assert sha(src)==d
                data=inject(src.read_text(encoding='utf8')).encode() if n=='zsearch.py' else src.read_bytes()
                if n.endswith('.py'):compile(data,n,'exec')
                if not (dest/n).exists():(dest/n).open('xb').write(data)
                assert data==(dest/n).read_bytes()
            pk[arm]={n:sha(dest/n) for n in files}
        write(W/'build.json',dict(script=sha(Path(__file__)),packages=pk,columns=columns,reasons=reasons))
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            list(ex.map(lambda x:subprocess.run([sys.executable,'-B',__file__,x[1],str(x[0]+1)],check=True),enumerate(pk)))
