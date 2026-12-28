"""Cold startup of the actual fourth export and representative whole-player replays."""
from pathlib import Path
import os,sys,time,shutil,hashlib,json
R=Path(__file__).resolve().parent
D=R.parent
C=D/'net4-product-dense'
S=D/'net4-product-walsh-fit'
W=S/'fast/run-4'
sys.path.insert(0,str(C))
from build import sha,read,put,persist,verify,MAIN,LIVE,HISTORIES
from cold import memory
from resource_lane import pin
from play import play
KEY='517058c6bc735138c9248c902515c29866f4e96445214e862d8bfa8e748fa85d'
LOCK='0598b1bf060433b259a10dededa70f63530eaec1548f0a56fef432de4ec584b7'

def check():
    lane=pin(10,False)
    assert __debug__ and verify(['dense'])==LOCK and sha(S/'fast/ready.json')==KEY
    assert sha(MAIN/'provenance.json')=='7f42f493f574c84a15066cab4307e7aff2867e7a08e540f83d08bf471331dc63'
    assert sha(LIVE/'cases.json')==HISTORIES
    hist=read(LIVE/'cases.json')
    record=read(W/'verified.json')
    trained=read(S/'pipeline.json')
    assert trained['state']=='complete' and record['steps']==198144 and record['lock']==KEY+'-epochs-4'
    model=W/'epoch-4.npz'
    assert sha(model)==record['exports'][model.name]==trained['weights']==read(W/'deltas.json')['weights']
    pins=read(C/'inputs.json')['engines']['dense'].copy()
    pins['weights.npz']=sha(model)
    assert read(S/'fast/ready.json')['parent']==sha(S/'ready.json')
    pins['zdense.py']=read(S/'ready.json')['files']['zdense.py']
    assert pins['zdense.py']==read(S/'kernel.json')['kernel']
    assert record['scores']['walsh32']['sha256']==sha(model)
    assert record['scores']['walsh32']['exact']==837
    pins.update({k:h for k,h in read(MAIN/'provenance.json')['file_sha256'].items() if k.startswith('syzygy/')})
    assert len(pins)==79 and sum(k.startswith('syzygy/') for k in pins)==70
    version=sys.version_info.minor
    assert version in (12,14)
    stage=R/'stage'/str(version)
    stage.mkdir(parents=True)
    total=0
    for name,h in pins.items():
        src=(MAIN/name if name.startswith('syzygy/') else model if name=='weights.npz' else S/name if name=='zdense.py' else C/'dense'/name)
        dst=stage/name
        dst.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src,dst)
        assert sha(dst)==h
        total+=dst.stat().st_size
    assert not (stage/'numba').exists()
    assert {f.relative_to(stage).as_posix() for f in stage.rglob('*') if f.is_file()}==set(pins)
    os.environ['NUMBA_CACHE_DIR']=str(stage/'numba')
    sys.path.insert(0,str(stage))
    start=time.perf_counter_ns()
    import agent
    elapsed=(time.perf_counter_ns()-start)/1e9
    import zengine,zeval,zboard,zpaired,zdense,sl_spec,zsearch,chess,numba,llvmlite,numpy
    for module in (agent,zengine,zeval,zboard,zpaired,zdense,sl_spec,zsearch):
        assert Path(module.__file__).resolve().parent==stage
    assert agent.WEIGHTS==sha(model) and zpaired.AVX2 and agent.TB is not None
    assert agent.TB.probe_wdl(chess.Board('7k/8/6K1/8/5Q2/8/8/8 w - - 0 1'))==2
    e=agent.ENGINE
    assert zdense.STRIDE==5232 and e.w2.shape==(41856,)
    assert e.w2.dtype==numpy.int16
    assert e.mode==1 and e.tt.nbytes==128*2**20 and zsearch.TT_BITS==23
    assert zsearch.FAST_LEGAL and zsearch.CORRECTIONS and zeval.CACHE_CHAINS
    # A cold deployment should also agree on a few full paths. No selection by timing.
    results=[]
    for slot in (0,39,77,103,141,201,240,267,306,327):
        assert hist[slot]['slot']==slot
        r=play(e,hist[slot])
        results.append(dict(slot=slot,result=r['result']))
    peak=memory()
    environment=dict(python=sys.version.split()[0],numpy=numpy.__version__,numba=numba.__version__,
                     chess=chess.__version__,llvmlite=llvmlite.__version__)
    assert read(C/f'cold-dense-{version}.json')['environment']==environment
    gates=dict(bytes=total<50000000,peak=max(peak.values())<2000000000,init=elapsed<30)
    persist(R/f'cold-{version}.json',dict(files=pins,script=sha(R/'package_check.py'),lock=LOCK,trained=KEY,
        lane=lane,environment=environment,seconds=elapsed,memory=peak,bytes=total,gates=gates,results=results))
    print(version,elapsed,peak,total,gates,len(results),flush=True)

if __name__=='__main__':check()
