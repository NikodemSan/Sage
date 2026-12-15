"""Generate isolated replay packages from the exact earlier diagnostic sources."""
import sys,os,json,hashlib,shutil,subprocess,concurrent.futures
from pathlib import Path
R=Path(__file__).resolve().parent
Q=R.parent/'net4-quiet-budget'
T=R.parent/'net4-quiet-time'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def write(p,v):
    with p.open('x',encoding='utf8',newline='') as f:json.dump(v,f,indent=1);f.write('\n')
def one(t,a,b):
    assert t.count(a)==1,a
    return t.replace(a,b)
fields='move rank depth stage red alpha beta full actual lo hi cut before after score reply exit ttm ttd tts flag childdepth incumbent history movescore'.split()
def gen(t):
    t=one(t,'SI_SIZE = 65','SI_SIZE = 128 + 768 * 32')
    def store(items,start=0):
        return '\n'.join('                sinfo[slot + %s] = %s'%(j,v) for j,v in enumerate(items.split(),start))
    anchor='            score = -negamax(bd, st, undo, hs, mvbuf, scbuf, c_depth, c_alpha, c_beta, sinfo, tinfo,'
    t=one(t,anchor,'''            # Only the root emits records. Replay through a designated child call.
            slot = 128 + 32 * sinfo[65]
            probe = is_root and sinfo[66] == sinfo[65] + 1
            if is_root:
                if sinfo[65] >= 768:
                    sinfo[SI_STOP] = 1
                    return 0
                if probe:
                    variant = sinfo[67]
                    if variant == 1 or variant == 3 or variant == 4:
                        c_depth = new_depth
                    if variant >= 2:
                        c_alpha = -INF
                        c_beta = INF
                        if variant != 4:
                            c_cut = no
'''+store('m legal depth stage red alpha beta new_depth c_depth -c_beta -c_alpha c_cut sinfo[SI_NODES]')+'\n'+store('sinfo[SI_ROOT_BEST] hscore move_score',22)+'\n'+anchor)
    anchor='            if not sinfo[SI_STOP]:\n                if alternate'
    t=one(t,anchor,'''            if is_root:
                sinfo[slot + 13] = sinfo[SI_NODES]
                sinfo[slot + 14] = score
                sinfo[65] += 1
                if probe and not sinfo[SI_STOP]:
                    sinfo[68] = 1
                    sinfo[SI_STOP] = 1
            if not sinfo[SI_STOP]:
                if alternate''')
    anchor='        if not pv_node and tt_depth >= depth:'
    t=one(t,anchor,'''        if ply == 1 and excluded == 0:
            loc = 128 + 32 * sinfo[65]
            sinfo[loc+17] = tt_move
            sinfo[loc+18] = tt_depth
            sinfo[loc+19] = tt_score
            sinfo[loc+20] = tt_flag
'''+anchor)
    anchor='    se_ok = (not is_root'
    t=one(t,anchor,'''    if ply == 1 and excluded == 0:
        sinfo[128 + 32 * sinfo[65] + 21] = depth
'''+anchor)
    front,tail=t.split('def negamax(')
    for a,reason,m in [('                return tt_score\n',2,'tt_move'),('            return static_eval\n',3,'0'),('                    return v\n',4,'0'),('                return null_score\n',5,'0'),('                return se_beta\n',6,'tt_move'),('    return best\n',1,'best_move')]:
        indent=a.split('return')[0]
        tail=one(tail,a,indent+'if ply == 1 and excluded == 0:\n'+indent+'    sinfo[128 + 32 * sinfo[65] + 15] = '+m+'\n'+indent+'    sinfo[128 + 32 * sinfo[65] + 16] = '+str(reason)+'\n'+a)
    return front+'def negamax('+tail
def build():
    prior=read(Q/'build.json');out={}
    for arm,files in prior['sources'].items():
        dest=R/'engines'/arm;dest.mkdir(parents=True,exist_ok=True)
        for n,d in files.items():
            src=Q/'engines'/arm/n
            assert sha(src)==d
            data=src.read_bytes()
            if n=='zsearch.py':
                data=gen(src.read_text(encoding='utf8')).encode()
                compile(data,n,'exec')
            if (dest/n).exists():assert (dest/n).read_bytes()==data
            else:(dest/n).open('xb').write(data)
        out[arm]={k:sha(dest/k) for k in files}
    write(R/'build.json',dict(prior=sha(Q/'build.json'),generator=sha(Path(__file__)),packages=out,fields=fields))
def launch(arm,lane):
    import ctypes
    if not ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*lane))):raise ctypes.WinError()
    p=R/'engines'/arm
    assert all(sha(p/k)==v for k,v in read(R/'build.json')['packages'][arm].items())
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    os.environ.update(SAGE_NUMBA_CACHE='1',NUMBA_CACHE_DIR=str(R/'cache'/arm),NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    sys.path.insert(0,str(p))
    import agent
    return agent.ENGINE
if __name__=='__main__':
    if len(sys.argv)>1:launch(sys.argv[1],int(sys.argv[2]))
    else:
        build()
        with concurrent.futures.ThreadPoolExecutor(3) as ex:
            list(ex.map(lambda x:subprocess.run([sys.executable,'-B',__file__,x[1],str(x[0]+1)],check=True),enumerate(read(R/'build.json')['packages'])))

