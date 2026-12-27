"""One local compilation option on the same chess code and same weights."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os, sys, hashlib, json, time, subprocess

R=Path(__file__).resolve().parent
D=R.parent
H=D/'net4-product-dense'
M=D/'sage-main-product'
C=D/'net4-product-dense-choices'
A=('control','trial')
CPUS=tuple(range(0,12,2))
TOOLS={'play.py':'7c4569da7dfdcfb36d1dcf4c2534f54c796931d6462384291b145947f1695734',
       'cold.py':'16556607bd561f3d561d4deb8c12314b7538aefc6c81a6082d1afaa4ff4aff16',
       'resource_lane.py':'ffac39669e17b401e86031655a956ccdd0af10249460c0cfaea41f4eaf028714'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,obj):
    with (R/p).open('xb') as f:f.write((json.dumps(obj,sort_keys=True,indent=1,allow_nan=False)+'\n').encode())
def prepare(kind):
    if kind=='dense':
        assert sha(C/'cold-12.json')=='19def10fe845d88c46f8f3d98c5c8be49891796d3c5ed3dd2badc6b95888a59b'
        src=C/'stage/12'
        control=read(C/'cold-12.json')['files']
    else:
        assert kind=='product'
        assert sha(M/'provenance.json')=='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
        src=M
        control=read(M/'provenance.json')['file_sha256']
    assert control['zboard.py']=='ff52f3d09f74cad08c609f5f0abb7a5abec1d1aef21b28a053c0be8b9a04b85f'
    specs={}
    for arm in A:
        pins={}
        directory=R/arm
        directory.mkdir()
        for name,h in control.items():
            assert sha(src/name)==h
            raw=(src/name).read_bytes()
            if arm=='trial' and name=='zboard.py':
                anchor=b'    def deco(fn):\n'
                assert raw.count(anchor)==1
                raw=raw.replace(anchor,anchor+b'''        # These kernels only borrow their caller's arrays. They return
        # scalars or None. Keep normal NRT handling at the Python clock boundary.
        if fn.__name__ != "check_time":
            kw["_nrt"] = False
''')
                compile(raw,name,'exec')
            dest=directory/name
            dest.parent.mkdir(exist_ok=True,parents=True)
            with dest.open('xb') as f:f.write(raw)
            pins[name]=sha(dest)
        assert sum((directory/n).stat().st_size for n in pins)<50_000_000
        specs[arm]=pins
    assert specs['control']==control
    assert [k for k in control if control[k]!=specs['trial'][k]]==['zboard.py']
    save('spec.json',dict(players=specs,parent=kind,tools={**TOOLS,'build.py':sha(H/'build.py')},
                          cases=sha(D/'net4-product-quiet-live/cases.json'),
                          scripts={n:sha(R/n) for n in ('compare.py','PLAN.md')}))

def worker(arm,part):
    spec=read(R/'spec.json')
    assert all(sha(H/n)==h for n,h in spec['tools'].items())
    assert all(sha(R/n)==h for n,h in spec['scripts'].items())
    assert spec['cases']=='bad688903d9b16e97f6a2601c6accb13d03cf2454b3fa2c80f04783bcdee31dc'
    sys.path.insert(0,str(H))
    from resource_lane import pin
    from cold import memory
    from play import play,cases
    items=cases()
    cold=part=='cold'
    cpu=10 if cold else int(part)
    lane=pin(cpu,False)
    folder=R/arm
    assert all(sha(folder/n)==h for n,h in spec['players'][arm].items())
    cache=R/('cache-'+arm)
    if cold:cache.mkdir()
    else:assert cache.is_dir()
    os.environ['NUMBA_CACHE_DIR']=str(cache)
    sys.path.insert(0,str(folder))
    start=time.perf_counter()
    import agent
    elapsed=time.perf_counter()-start
    import zboard, zsearch, zeval, zengine, chess, numba, numpy
    assert all(Path(m.__file__).resolve().parent==folder for m in (agent,zboard,zsearch,zengine,zeval))
    assert agent.WEIGHTS==spec['players'][arm]['weights.npz'] and agent.TB is not None
    assert agent.ENGINE.tt.nbytes==128*2**20 and zsearch.TT_BITS==23
    assert all(fn.targetoptions.get('_nrt',True)==(arm=='control') for fn in
               (zboard.make_move,zboard.attacked,zsearch.negamax,zsearch.qsearch,zeval.evaluate))
    assert zsearch.check_time.targetoptions.get('_nrt',True)
    if cold:
        baseline=play(agent.ENGINE,items[0])
        # Exercise abort and the clock bridge with the same engine object.
        agent.ENGINE.new_game()
        move,_,_=agent.ENGINE.search(chess.STARTING_FEN,2,3,max_depth=64,allow_rescue=False)
        assert chess.Board().parse_uci(move)
        row=dict(seconds=elapsed,peak=memory(),example=baseline['result'],cpu=lane,
                 python=sys.version.split()[0],chess=chess.__version__,numpy=numpy.__version__,
                 numba=numba.__version__,spec=sha(R/'spec.json'))
        save(arm+'-cold.json',row)
        print(arm,'cold',elapsed,row['peak'],flush=True)
        if arm=='trial':assert elapsed<30
    else:
        play(agent.ENGINE,items[0])
        results={i:play(agent.ENGINE,items[i]) for i in range(CPUS.index(cpu),328,len(CPUS))}
        save(arm+'-'+part+'.json',dict(cpu=lane,peak=memory(),items=results,spec=sha(R/'spec.json')))
    assert max(memory().values())<2_000_000_000

def launch(arm,part):
    subprocess.run([sys.executable,'-B','-u',__file__,'worker',arm,str(part)],cwd=R,check=True)

def result():
    os.environ['OPENBLAS_NUM_THREADS']='1'
    import numpy as np
    times={}
    control={}
    cold=[read(R/(a+'-cold.json')) for a in A]
    assert cold[0]['example']==cold[1]['example']
    for arm in A:
        for cpu in CPUS:
            row=read(R/f'{arm}-{cpu}.json')
            assert row['cpu']['cpu']==cpu and row['spec']==sha(R/'spec.json')
            for i,x in row['items'].items():
                i=int(i)
                assert CPUS[i%6]==cpu and (arm,i) not in times
                if arm=='control':control[i]=x['result']
                else:assert x['result']==control[i],i
                times[arm,i]=x['wall_ns'],x['cpu_ns']
    assert sorted(control)==list(range(328)) and len(times)==656
    nodes=sum(x['nodes'] for x in control.values())
    raw=np.array([[times[a,i] for i in range(328)] for a in A])
    r=np.log(raw[0,:,0]/raw[1,:,0])
    boot=np.random.default_rng(27122642).choice(r,(20000,328)).mean(axis=1)
    wall=float(np.exp(r.mean()))
    bound=np.exp(np.quantile(boot,[.025,.975])).tolist()
    agg=(raw[0].sum(0)/raw[1].sum(0)).tolist()
    lanes=[float(np.exp(r[i::6].mean())) for i in range(6)]
    saved=cold[0]['seconds']-cold[1]['seconds']
    report=dict(nodes=nodes,exact=len(control),speed=wall,paired_95=bound,cpu_speed=agg[1],
                total_speed=agg[0],lanes=lanes,cold_saved=saved,spec=sha(R/'spec.json'),
                qualifies=wall>=1.08 and bound[0]>1.04 and agg[1]>1.04,
                reserve_for_startup=saved>=3 and wall>=.995)
    save('result.json',report)
    print(report)

def main(command,*args):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    if command=='worker':return worker(*args)
    if command=='result':return result()
    assert command=='run'
    prepare(*args)
    for arm in A:launch(arm,'cold')
    with ThreadPoolExecutor(max_workers=6) as pool:
        for phase in (0,1):
            jobs=[pool.submit(launch,A[(i+phase)%2],cpu) for i,cpu in enumerate(CPUS)]
            for job in jobs:job.result()
    result()

if __name__=='__main__':main(*sys.argv[1:])
