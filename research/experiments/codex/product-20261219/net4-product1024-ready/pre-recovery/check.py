"""Read-only, post-match resource and Python-version check. No cache or engine writes."""
import time
import sys,os,json,hashlib,subprocess,ctypes,platform
from pathlib import Path
R=Path(__file__).resolve().parent
M=R.parent/'net4-product1024-confirmation'
E=M/'evidence'
H=R.parent/'net4-width512-depth-rows'/'roots.json'
ARMS=('trial','control')
CPU=8
def read(p):return json.loads(p.read_bytes())
def save(p,v):
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(v,f,indent=1,sort_keys=True)
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def sources():
    assert read(E/'job-status.json')['status']=='verified'
    assert sha(E/'plan.json')==read(E/'SUMMARY.json')['plan_sha256']=='37d945f51baeadf04d062b00e4ad4867f071394e910d6d94ee25476e5690432d'
    assert sha(H)=='06eddc109bbb5547125f11a10f81e56a6d3c874f347eee22c6fe70e5ee6542bf'
    sizes={}
    for arm,manifest in read(E/'plan.json')['files'].items():
        files={M/'engines'/arm/f:v for f,v in manifest.items()}
        assert len(files)==78 and all(sha(k)==v for k,v in files.items())
        size=sum(f.stat().st_size for f in files)
        assert size<50000000
        sizes[arm]=size
    return dict(plan=sha(E/'plan.json'),code=sha(R/'check.py'),source=sha(H),bytes=sizes)
def memory():
    class Mem(ctypes.Structure):
        _fields_=[('cb',ctypes.c_uint32),('faults',ctypes.c_uint32)]+[(k,ctypes.c_size_t) for k in
            'peak_rss rss peak_paged paged peak_nonpaged nonpaged committed peak_committed private'.split()]
    m=Mem()
    m.cb=ctypes.sizeof(m)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(m),m.cb)
    return dict(peak_rss=m.peak_rss,peak_commit=m.peak_committed,rss=m.rss,private=m.private)
def child(ver,arm,start):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<CPU)
    assert sys.version_info[:2]==(3,int(ver))
    path=M/'engines'/arm
    sys.path.insert(0,str(path))
    cold=time.perf_counter()
    import agent
    t=time.perf_counter()
    import numpy,numba,llvmlite,chess,zengine
    meta=dict(cpu=CPU,python=platform.python_version(),numpy=numpy.__version__,numba=numba.__version__,
              llvm=llvmlite.__version__,chess=chess.__version__,cache=os.environ['SAGE_NUMBA_CACHE'],
              agent_s=t-cold,through_ready_s=t-float(start),imported=memory())
    assert Path(agent.__file__).resolve()==path/'agent.py'
    assert agent.WEIGHTS==read(M/'pins.json')[arm]['weights.npz'] and agent.TB
    e=agent.ENGINE
    assert e.tt.nbytes==128*1024**2
    roots=[r for r in read(H) if r['group']=='A'][::2]
    assert len(roots)==24
    observed=[]
    for r in roots:
        e.new_game()
        p=chess.Board()
        for u in r['root']['moves']:
            e.set_position(p.fen())
            p.push_uci(u)
        assert p.is_valid() and p.fen()==r['root']['fen']
        result=e.search(p.fen(),1000000,1000000,max_depth=12,allow_rescue=False)
        assert p.parse_uci(result[0]) and e.last_info['stats']['stop']==0
        it=[{k:v for k,v in x.items() if k!='ms'} for x in e.last_info['iterations']]
        observed.append(dict(i=r['i'],result=result,it=it,nodes=e.last_info['stats']['nodes']))
    e.new_game()
    p=chess.Board(roots[0]['root']['fen'])
    before=time.perf_counter()
    move=agent.get_move(p.fen(),3000)
    used=time.perf_counter()-before
    assert p.parse_uci(move) and not e.last_info.get('fallback') and 0<used<3
    out=dict(meta=meta,arm=arm,sha=agent.WEIGHTS,trace=observed,wire_move=move,wire_s=used,after=memory())
    save(R/f'{arm}-3{ver}.json',out)
def main():
    pin=sources()
    env={k:v for k,v in os.environ.items() if not k.startswith(('SAGE_','NUMBA_'))}
    env.update(SAGE_NUMBA_CACHE='0',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    summary={}
    ver={'12':str(R.parent/'net4-data-rebuild/.venv/Scripts/python.exe'),'14':sys.executable}
    for arm in ARMS:
        first=None
        for k,exe in ver.items():
            name=arm+'-3'+k
            path=R/(name+'.json')
            if not path.exists():
                with (R/(name+'.log')).open('ab') as fp:
                    subprocess.run([exe,'-B',__file__,k,arm,str(time.perf_counter())],env=env,creationflags=subprocess.CREATE_NO_WINDOW,
                         check=True,stderr=fp,stdout=fp,timeout=180)
            r=read(path)
            assert r['arm']==arm and r['sha']==read(M/'pins.json')[arm]['weights.npz']
            if first is None:first=r['trace']
            assert len(first)==24 and first==r['trace']
            m=r['meta']
            summary[name]=dict(ready_s=m['through_ready_s'],import_ok=m['through_ready_s']<30,
                     peak=r['after'],memory_ok=max(r['after'].values())<2000000000,nodes=sum(x['nodes'] for x in first),sha=sha(path))
            print(name,summary[name],flush=True)
    assert sources()==pin
    save(R/'checked.json',dict(sources=pin,result=summary))
if __name__=='__main__':
    if len(sys.argv)>1:child(*sys.argv[1:])
    else:main()
