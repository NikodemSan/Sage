"""Run six fixed-node lanes, one independent SF18 per physical core."""
from paths import *
import ctypes
import subprocess
import chess
import chess.engine
import platform
from concurrent.futures import ThreadPoolExecutor
import csv
import io

N=60000
LANES=6
BATCH=128


def worker(k):
    pid=ctypes.c_void_p(-1)
    kernel=ctypes.WinDLL('kernel32')
    assert kernel.SetProcessAffinityMask(pid,1<<(2*k))
    process_mask=ctypes.c_size_t()
    system_mask=ctypes.c_size_t()
    assert kernel.GetProcessAffinityMask(pid,ctypes.byref(process_mask),ctypes.byref(system_mask))
    assert process_mask.value==1<<(2*k)
    panel=read(checked(AREA/'panel.json',read(ROOT/'panel_summary.json')['panel']))
    tasks=list(enumerate(panel))[k::LANES]
    sub=AREA/f'judge-{k}'
    sub.mkdir(exist_ok=True)
    with chess.engine.SimpleEngine.popen_uci(str(checked(FISH,SF)),creationflags=subprocess.CREATE_NO_WINDOW) as engine:
        assert 'Stockfish 18' in engine.id['name']
        engine.configure({'Threads':1,'Hash':16})
        engine.ping()
        # New processes inherit affinity. Verify it before accepting work.
        op=kernel.OpenProcess
        op.restype=ctypes.c_void_p
        handle=ctypes.c_void_p(op(0x400,False,engine.transport.get_pid()))
        assert handle.value
        try:
            assert kernel.GetProcessAffinityMask(handle,ctypes.byref(process_mask),ctypes.byref(system_mask))
            assert process_mask.value==1<<(2*k)
        finally:
            assert kernel.CloseHandle(handle)
        put(sub/'settings.json',dict(cpu=2*k,engine=engine.id,threads=1,hash_mib=16,game='fresh',
                                     chess=chess.__version__,sf=SF,nodes=N,python=platform.python_version(),
                                     panel=sha(AREA/'panel.json'),code=sha(ROOT/'judge.py')))
        for start in range(0,len(tasks),BATCH):
            path=sub/f'{start:04d}.json'
            items=tasks[start:start+BATCH]
            if path.exists():
                assert [v['row'] for v in read(path)]==[i for i,x in items]
                continue
            results=[]
            for i,x in items:
                board=chess.Board(x['fen'])
                info=engine.analyse(board,chess.engine.Limit(nodes=N),game=object())
                s=info['score'].relative
                assert info['nodes']>=N or s.is_mate()
                assert info['pv'][0] in board.legal_moves
                results.append(dict(row=i,judge=s.score(mate_score=32000),mate=s.mate(),
                                    depth=info['depth'],nodes=info['nodes'],best=info['pv'][0].uci()))
            put(path,results)
    print('finished',k,len(tasks),flush=True)


def run(k):
    subprocess.run([sys.executable,'-B',__file__,str(k)],check=True,creationflags=subprocess.CREATE_NO_WINDOW)


def combine():
    panel=read(checked(AREA/'panel.json',read(ROOT/'panel_summary.json')['panel']))
    scores=[]
    settings=[]
    for k in range(LANES):
        sub=AREA/f'judge-{k}'
        settings.append(read(sub/'settings.json'))
        assert settings[-1]['code']==sha(ROOT/'judge.py')
        for path in sorted(sub.glob('[0-9]*.json')):
            scores.extend(read(path))
    rows=[]
    for i,(x,y) in enumerate(zip(panel,sorted(scores,key=lambda v:v['row']),strict=True)):
        assert i==y['row']
        rows.append({a:x[a] for a in ('arm','i','index','pieces','black','raw','outcome','product')}|y)
    buf=io.StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    p=ROOT/'scores.csv'
    if p.exists():
        assert p.read_bytes()==buf.getvalue().encode()
    else:
        p.write_bytes(buf.getvalue().encode())
    put(ROOT/'judgement.json',dict(lanes=settings,rows=len(rows),scores=sha(p),nodes=sum(r['nodes'] for r in rows),
                                   mates=sum(r['mate'] is not None for r in rows)))


if __name__=='__main__':
    if len(sys.argv)==2:
        worker(int(sys.argv[1]))
    else:
        pinned_tools()
        with ThreadPoolExecutor(LANES) as pool:
            list(pool.map(run,range(LANES)))
        combine()
