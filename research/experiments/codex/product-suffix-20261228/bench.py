"""One lane, two persistent processes, no simultaneous search, saved reference on every call."""
from pathlib import Path
import time,json,sys,os,subprocess
from contextlib import contextmanager
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,P,L,doc,sha,read

def worker(kind,cpu):
    sys.path[:0]=[str(R/kind),str(P)]
    from resource_lane import pin
    lane=pin(cpu)
    os.environ['SAGE_NUMBA_CACHE']='0'
    from play import cases,play
    import zengine,zboard,zsearch,zeval,numpy as np,numba,llvmlite,chess
    for m in zengine,zboard,zsearch,zeval:
        assert Path(m.__file__).parent==R/kind
    assert zsearch.SI_SIZE==12 and zsearch.TT_BITS==23 and zsearch.CORRECTIONS and zsearch.FAST_LEGAL
    e=zengine.Engine(str(R/kind/'weights.npz'))
    assert e.mode==1 and e.tt.nbytes==128*2**20
    v=[sys.version.split()[0],np.__version__,numba.__version__,llvmlite.__version__,chess.__version__]
    extra={}
    if hasattr(zsearch,'tactical_tail'):
        from test_tails import check
        extra['tails']=check()
    if (R/kind/'zpaired.py').exists():
        import zpaired
        assert Path(zpaired.__file__).parent==R/kind and zpaired.AVX2
        extra['avx2']=True
    items=cases()
    e.new_game()
    import chess
    assert e.search(chess.STARTING_FEN,100000,100000,max_depth=10)[:3]==('e2e4',41,10)
    assert e.last_info['stats']['nodes']==14973
    print(json.dumps(dict(lane=lane,versions=v,arm=kind,extra=extra)),flush=True)
    for line in sys.stdin:
        if line.strip()=='quit':
            break
        rec=play(e,items[int(line)])
        print(json.dumps(rec),flush=True)


@contextmanager
def child(kind,cpu):
    p=subprocess.Popen([sys.executable,'-B',str(R/'bench.py'),'worker',kind,str(cpu)],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        header=json.loads(p.stdout.readline())
        assert header['arm']==kind and header['lane']['cpu']==cpu
        yield p,header
    finally:
        if p.poll() is None:
            try:
                p.stdin.write('quit\n')
                p.stdin.flush()
            except BrokenPipeError:
                pass
        assert p.wait(timeout=120)==0


def run():
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    spec=read(R/'frozen.json')
    assert spec['source']==sha(P/'inputs.json') and spec['play']==sha(P/'play.py')
    assert spec['lane']==sha(P/'resource_lane.py') and spec['histories']==sha(L/'cases.json')
    assert spec['timing']==sha(L/'timing1.json')
    assert all(sha(R/n)==h for n,h in spec['scripts'].items())
    for arm,files in spec['players'].items():
        assert all(sha(R/arm/n)==h for n,h in files.items())
    previous=read(L/'timing1.json')['rows']
    assert [r['slot'] for r in previous]==list(range(328))
    assert not (R/'timing.json').exists()
    rows=[]
    cpu=8
    with child('base',cpu) as (a,ha), child('trial',cpu) as (b,hb):
        assert ha['versions']==hb['versions']
        print(ha,hb,flush=True)
        for i,slot in enumerate(spec['slots']):
            arms=[('base',a),('trial',b)]
            if i%2:
                arms.reverse()
            row=dict(slot=slot,cpu=cpu,first=arms[0][0])
            for name,engine in arms:
                engine.stdin.write(str(slot)+'\n')
                engine.stdin.flush()
                row[name]=json.loads(engine.stdout.readline())
            for name,engine in arms:
                if row[name]['result']!=previous[slot]['base']['result']:
                    doc(R/'mismatch.json',dict(row=row,expected=previous[slot]['base']['result']))
                    raise AssertionError((slot,name))
            rows.append(row)
    doc(R/'timing.json',dict(workers=[ha,hb],lock=sha(R/'frozen.json'),rows=rows))
    print('All',len(rows),'histories exact')

if __name__=='__main__':
    if sys.argv[1:2]==['worker']:worker(sys.argv[2],int(sys.argv[3]))
    else:run()
