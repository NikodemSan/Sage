"""Follow-up on one-node returns and finite root windows."""
from build import *
def extend(t):
    t=one(t,'SI_SIZE = 128 + 768 * 32','SI_SIZE = 128 + 768 * 32 + 1024\nTREE = 128 + 768 * 32')
    front,tail=t.split('def negamax(')
    tail=one(tail,'    ply = st[ST_PLY]\n','''    ply = st[ST_PLY]
    if ply <= 8:
        sinfo[TREE+ply*100] = 0
''')
    tail=one(tail,'        if not pv_node and tt_depth >= depth:', '''        if not pv_node and tt_depth >= depth and not (ply == 1 and sinfo[66] == sinfo[65]+1 and sinfo[67] == 5):''')
    tail=one(tail,'                    if variant >= 2:', '                    if variant >= 2 and variant <= 4:')
    anchor='                sinfo[slot + 0] = m'
    tail=one(tail,anchor,'''                    if variant >= 6:
                        c_depth = new_depth
                        c_cut = no
                        c_beta = -alpha
                        c_alpha = -beta
                        if variant == 7:
                            c_alpha = -alpha - 2
                        if variant == 8:
                            c_beta = -alpha + 25
'''+anchor)
    tail=one(tail,'        if score > best:\n            best = score','''        if score > best:
            if ply >= 1 and ply <= 8:
                base = TREE + ply*100
                sinfo[base] = 1
                sinfo[base+1] = m
                sinfo[base+2] = depth
                sinfo[base+3] = legal
                sinfo[base+4] = red
                sinfo[base+5] = stage
                sinfo[base+6] = score
                sinfo[base+7] = alpha
                sinfo[base+8] = beta
                sinfo[base+9] = c_depth
                if ply < 8:
                    count = sinfo[base+100]
                    sinfo[base] += count
                    for offset in range(count*9):
                        sinfo[base+10+offset] = sinfo[base+101+offset]
            best = score''')
    tail=one(tail,'                    sinfo[68] = 1\n                    sinfo[SI_STOP] = 1','''                    sinfo[68] = 1
                    if sinfo[67] != 9:
                        sinfo[SI_STOP] = 1
                    else:
                        break''')
    return front+'def negamax('+tail
def package(arm):return R/'detail'/arm
def load_engine(arm,lane):
    import ctypes
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*lane)))
    path=package(arm)
    assert all(sha(path/k)==v for k,v in read(R/'detail-build.json')['packages'][arm].items())
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    os.environ.update(SAGE_NUMBA_CACHE='1',NUMBA_CACHE_DIR=str(R/'cache-detail'/arm),NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    sys.path.insert(0,str(path))
    import agent
    return agent.ENGINE
if __name__=='__main__':
    if len(sys.argv)>1:load_engine(sys.argv[1],int(sys.argv[2]))
    else:
        pk={}
        for arm,files in read(R/'build.json')['packages'].items():
            dest=package(arm);dest.mkdir(parents=True,exist_ok=True)
            for n,d in files.items():
                src=R/'engines'/arm/n
                assert sha(src)==d
                data=extend(src.read_text(encoding='utf8')).encode() if n=='zsearch.py' else src.read_bytes()
                with (dest/n).open('xb') as f:f.write(data)
            pk[arm]={n:sha(dest/n) for n in files}
        write(R/'detail-build.json',dict(script=sha(Path(__file__)),packages=pk))
        with concurrent.futures.ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda x:subprocess.run([sys.executable,'-B',__file__,x[1],str(x[0]+1)],check=True),enumerate(pk)))

