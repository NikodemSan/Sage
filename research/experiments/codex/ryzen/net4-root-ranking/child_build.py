"""Use the same instrumentation at ply one under the first root child only."""
from build import *
def transform(t):
    a,b=t.split('def negamax(')
    b=one(b,'    is_root = ply == 0','''    is_root = ply == 0
    active = sinfo[69] != 0''')
    b=one(b,'    excluded = ss[row, SS_EXCL]','''    excluded = ss[row, SS_EXCL]
    emit = (is_root and not active) or (active and ply == 1 and excluded == 0 and sinfo[70] == 1)''')
    before,part=b.split('            # Only the root emits records.')
    part='            # Record the selected level.\n'+part.split('\n',1)[1]
    part=one(part,'            probe = is_root and','''            if active and is_root:
                sinfo[70] += 1
            probe = emit and''')
    part=part.replace('            if is_root:\n                if sinfo[65]', '            if emit:\n                if sinfo[65]').replace('            if is_root:\n                sinfo[slot + 13]', '            if emit:\n                sinfo[slot + 13]')
    part=one(part,'                sinfo[slot + 22] = sinfo[SI_ROOT_BEST]','                sinfo[slot + 22] = best_move if active else sinfo[SI_ROOT_BEST]')
    part=one(part,'                    if variant >= 2:', '''                    if variant >= 6:
                        c_depth = new_depth
                        c_alpha = -beta
                        c_beta = -alpha
                        c_cut = no
                    elif variant >= 2:''')
    part=one(part,'                    sinfo[68] = 1\n                    sinfo[SI_STOP] = 1','''                    sinfo[68] = 1
                    if sinfo[67] == 9:
                        break
                    sinfo[SI_STOP] = 1''')
    part=one(part,'            if emit:\n                sinfo[slot + 13]', '''            if active and is_root and sinfo[70] == 1 and not sinfo[SI_STOP]:
                sinfo[71] = score
                sinfo[72] = sinfo[SI_NODES]
            if emit:
                sinfo[slot + 13]''')
    b=before+part
    # Suppress parent metadata writes in reply recording mode.
    b=b.replace('if ply == 1 and excluded == 0:\n','if not active and ply == 1 and excluded == 0:\n')
    return a+'def negamax('+b
def child_engine(arm,lane):
    import ctypes
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*lane)))
    path=R/'child'/arm
    assert all(sha(path/k)==v for k,v in read(R/'child-build.json')['packages'][arm].items())
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    os.environ.update(SAGE_NUMBA_CACHE='1',NUMBA_CACHE_DIR=str(R/'cache-child'/arm),NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    sys.path.insert(0,str(path))
    import agent
    return agent.ENGINE
if __name__=='__main__':
    if len(sys.argv)>1:child_engine(sys.argv[1],int(sys.argv[2]))
    else:
        pk={}
        for arm in ['pin','pawn-key']:
            files=read(R/'build.json')['packages'][arm]
            dest=R/'child'/arm;dest.mkdir(parents=True,exist_ok=True)
            for n,d in files.items():
                src=R/'engines'/arm/n
                assert sha(src)==d
                data=transform(src.read_text(encoding='utf8')) if n=='zsearch.py' else None
                if data:assert data.count('if emit:')==2
                with (dest/n).open('xb') as f:f.write(data.encode() if data else src.read_bytes())
            pk[arm]={n:sha(dest/n) for n in files}
        write(R/'child-build.json',dict(script=sha(Path(__file__)),packages=pk))
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            list(ex.map(lambda x:subprocess.run([sys.executable,'-B',__file__,x[1],str(x[0]+1)],check=True),enumerate(pk)))

