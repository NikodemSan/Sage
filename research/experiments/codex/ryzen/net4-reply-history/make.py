from pathlib import Path
import sys,os,ctypes
W=Path(__file__).resolve().parent
P=W.parent/'net4-root-ranking'
sys.path.insert(0,str(P))
from build import *
cols='slot move rank stage depth new actual red alpha beta score before after history order cap check tt pv cut'.split()
def trace(t):
    # Extended buffer supplied by the replay wrapper for target decisions only.
    a,b=t.split('def negamax(')
    b=one(b,'    if watched:\n        sinfo[SI_W_LIST]', '''    record = ply == 1 and excluded == 0 and sinfo[70] != 0
    if watched:
        sinfo[SI_W_LIST]''')
    b=one(b,'            score = -negamax(','''            trail = 0
            if record:
                if sinfo[71] >= 16000:
                    sinfo[SI_STOP] = 1
                    return 0
                trail = 25000 + 20 * sinfo[71]
                sinfo[71] += 1
'''+''.join(f'                sinfo[trail + {i}] = {x}\n' for i,x in enumerate('sinfo[65] m legal stage depth new_depth c_depth red alpha beta 0 sinfo[SI_NODES] 0 hscore move_score is_capture gives_check tt_move pv_node c_cut'.split()))+'            score = -negamax(')
    b=one(b,'            if is_root:\n                sinfo[slot + 13]', '''            if trail:
                sinfo[trail + 10] = score
                sinfo[trail + 12] = sinfo[SI_NODES]
            if is_root:
                sinfo[slot + 13]''')
    return a+'def negamax('+b
def engine(arm,i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    path=W/'engines'/arm
    assert all(sha(path/n)==h for n,h in read(W/'make.json')['sources'][arm].items())
    os.environ.update(NUMBA_CACHE_DIR=str(W/'cache'/arm),SAGE_NUMBA_CACHE='1',OPENBLAS_NUM_THREADS='1',NUMBA_NUM_THREADS='1')
    sys.path.insert(0,str(path))
    import agent
    return agent.ENGINE
if __name__=='__main__':
    if len(sys.argv)>1:engine(sys.argv[1],int(sys.argv[2]))
    else:
        sources={}
        for arm,files in read(P/'build.json')['packages'].items():
            dest=W/'engines'/arm;dest.mkdir(parents=True)
            for n,h in files.items():
                src=P/'engines'/arm/n
                assert sha(src)==h
                data=trace(src.read_text()).encode() if n=='zsearch.py' else src.read_bytes()
                if n.endswith('.py'):compile(data,n,'exec')
                (dest/n).open('xb').write(data)
            sources[arm]={n:sha(dest/n) for n in files}
        write(W/'make.json',dict(script=sha(Path(__file__)),sources=sources,parent=sha(P/'build.json'),cols=cols))
        with concurrent.futures.ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda v:subprocess.run([sys.executable,'-B',__file__,v[1],str(v[0])],check=True),enumerate(sources)))

