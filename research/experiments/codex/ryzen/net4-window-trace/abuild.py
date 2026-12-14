from window import *
def modify(txt):
    txt=one(txt,'            elif se_beta >= beta:', '''            elif se_beta >= beta:
                sinfo[100+int(pv_node)] += 1
                this_mc = hs[st[ST_HISTLEN]+ply] == sinfo[96] and sinfo[99] == 0
                if this_mc:
                    sinfo[99] = sinfo[SI_NODES]
                    sinfo[105] = depth
                    sinfo[106] = se_beta
                    sinfo[107] = beta
                if (pv_node and sinfo[91] & 2) or (this_mc and sinfo[92] & 2):
                    sinfo[97] += 1
                else:''')
    start=txt.index('                else:\n',txt.index('sinfo[107] = beta'))+len('                else:\n')
    end=txt.index('            elif tt_score >= beta:',start)
    txt=txt[:start]+''.join('    '+line for line in txt[start:end].splitlines(True))+txt[end:]
    return one(txt,'                tt_ext = -1','''                sinfo[102+int(pv_node)] += 1
                this_neg = hs[st[ST_HISTLEN]+ply] == sinfo[95] and sinfo[98] == 0
                if this_neg:
                    sinfo[98] = sinfo[SI_NODES]
                    sinfo[108] = depth
                if (pv_node and sinfo[91] & 1) or (this_neg and sinfo[92] & 1):
                    sinfo[94] += 1
                else:
                    tt_ext = -1''')
def load_engine(arm,lane):
    import ctypes
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*lane)))
    path=W/'test'/arm
    assert all(sha(path/k)==v for k,v in read(W/'abuild.json')['packages'][arm].items())
    os.environ.update(SAGE_NUMBA_CACHE='1',NUMBA_CACHE_DIR=str(W/'acache'/arm),NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    sys.path.insert(0,str(path))
    import zsearch
    return zsearch
if __name__=='__main__':
    if len(sys.argv)>1:load_engine(sys.argv[1],int(sys.argv[2]))
    else:
        pk={}
        for arm,files in read(W/'build.json')['packages'].items():
            dest=W/'test'/arm;dest.mkdir(parents=True,exist_ok=True)
            for n,d in files.items():
                src=W/'engines'/arm/n
                assert sha(src)==d
                data=modify(src.read_text(encoding='utf8')).encode() if n=='zsearch.py' else src.read_bytes()
                if n.endswith('.py'):compile(data,n,'exec')
                if not (dest/n).exists():(dest/n).open('xb').write(data)
                assert data==(dest/n).read_bytes()
            pk[arm]={n:sha(dest/n) for n in files}
        write(W/'abuild.json',dict(script=sha(Path(__file__)),packages=pk))
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            list(ex.map(lambda x:subprocess.run([sys.executable,'-B',__file__,x[1],str(x[0]+1)],check=True),enumerate(pk)))

