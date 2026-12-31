"""Compile independent stock and candidate modules and compare identical searches."""
import difflib, hashlib, json, os, sys, time
from pathlib import Path
from multiprocessing import get_context
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BOOK=HERE.parent/'correction-fit-20261231'/'openings.json'
CORES=[0,2,4,6]
NAMES=['stock','masks','skip','both']
def change(s,x,y):
    assert s.count(x)==1, x
    return s.replace(x,y)

def sources(mask):
    z=(ROOT/'zsearch.py').read_text('utf8')
    e=(ROOT/'zeval.py').read_text('utf8')
    if mask&1:
        z=change(z,'    ST_HALF,','    ST_EP,\n    ST_HALF,')
        z=change(z,'        n = gen_moves(bd, st, mv, True)', '''        # Updated accumulators include every attacked square. En passant and
        # quiet promotions need separate treatment even when no enemy is hit.
        need_moves = True
        if acc[ply, 0, w1.shape[1]] and acc[ply, 1, w1.shape[1]] and not st[ST_EP]:
            planes = sets(acc, ply)
            penultimate = np.uint64(0x00FF000000000000 if side == WHITE else 0x000000000000FF00)
            if not (planes[8 + side] & planes[side ^ 1]) and not (
                planes[2] & planes[side] & penultimate
            ):
                need_moves = False
        n = gen_moves(bd, st, mv, True) if need_moves else 0''')
        z=change(z,'''    if THREATHIST:
        thr = threat_map(st, side)
        ss[row, SS_THR] = thr''','')
        anchor='    prev_pt = ss[row - 1, SS_PT] if ply >= 1 else -1'
        z=change(z,anchor,'''    if THREATHIST:
        if acc[ply, 0, w1.shape[1]] and acc[ply, 1, w1.shape[1]]:
            thr = np.int64(sets(acc, ply)[8 + (side ^ 1)])
        else:
            thr = threat_map(st, side)
        ss[row, SS_THR] = thr
'''+anchor)
    if mask&2:
        e=change(e,'''    if ply > 1 and not (acc[ply - 1, 0, h] and acc[ply - 1, 1, h]):
        update(acc, ply - 1, w1)''','''    # update already locates the nearest valid ancestor for each side.
    # A missing parent may never be evaluated or needed by a second child.''')
    return {'zsearch.py':z,'zeval.py':e}

def generate(mask):
    folder=HERE/'build'/NAMES[mask]
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'params.json').write_bytes((ROOT/'params.json').read_bytes())
    patch=[]
    for name,value in sources(mask).items():
        (folder/name).write_text(value,encoding='utf8',newline='\n')
        patch.extend(difflib.unified_diff((ROOT/name).read_text('utf8').splitlines(True),
                     value.splitlines(True),'a/'+name,'b/'+name))
    if mask:
        (HERE/(NAMES[mask]+'.patch')).write_text(''.join(patch),encoding='utf8',newline='\n')
    return folder

def pin(cpu):
    import ctypes
    k=ctypes.windll.kernel32
    k.GetCurrentProcess.restype=ctypes.c_void_p
    k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
    if not k.SetProcessAffinityMask(k.GetCurrentProcess(),1<<cpu):
        raise ctypes.WinError()

def run(slot,masks,sync,start,count,tag):
    mask=masks[slot]
    pin(CORES[slot])
    for key in list(os.environ):
        if key.startswith(('NUMBA_','SAGE_')): del os.environ[key]
    os.environ['SAGE_NUMBA_CACHE']='0'
    folder=generate(mask)
    sys.path[:0]=[str(folder),str(ROOT),str(ROOT/'testing')]
    import agent, chess, zsearch, zeval
    import check_sage65 as check
    assert Path(zsearch.__file__).parent==Path(zeval.__file__).parent==folder
    assert agent.WEIGHTS=='ae95185347ce0efaeaa2a2ae6211a1584d37c9219c04de5c8eaa7faf65b79e71'
    assert check.settings_match()
    assert json.loads(json.dumps(list(check.traces(agent))))==json.loads(check.TRACES.read_bytes())['fixtures']
    print(NAMES[mask],'24 exact fixtures',flush=True)
    e=agent.ENGINE
    rows=[]
    fens=json.loads(BOOK.read_bytes())['reserve'][start:start+count]
    assert len(fens)==count
    for i,fen in enumerate(fens):
        if i%4==0:
            sync.wait(150)
            core=CORES[(slot+i//4)%len(masks)]
            pin(core)
            sync.wait(150)
        e.new_game()
        e.sinfo[:]=0
        t=time.perf_counter_ns()
        m,cp,d=e.search(fen,1000000,1000000,max_depth=15,allow_rescue=False)
        ns=time.perf_counter_ns()-t
        assert chess.Board(fen).parse_uci(m) and not e.last_info['stats']['stop']
        trace=[{k:v for k,v in it.items() if k!='ms'} for it in e.last_info['iterations']]
        digest=hashlib.sha256(json.dumps(trace,sort_keys=True).encode()).hexdigest()
        rows.append([m,int(cp),int(d),int(e.sinfo[0]),digest,core,ns])
    (HERE/f'{tag}-{mask}.json').write_text(json.dumps(rows)+'\n',newline='\n')

def main(masks,start,count,tag):
    ctx=get_context('spawn')
    sync=ctx.Barrier(len(masks))
    workers=[ctx.Process(target=run,args=(i,masks,sync,start,count,tag)) for i in range(len(masks))]
    for w in workers: w.start()
    for w in workers: w.join()
    assert all(w.exitcode==0 for w in workers)
    total=0
    for mask in masks:
        rows=json.loads((HERE/f'{tag}-{mask}.json').read_bytes())
        ns=sum(r[-1] for r in rows)
        if not mask: ref=rows; total=ns
        mismatch=[i for i,(a,b) in enumerate(zip(ref,rows)) if a[:5]!=b[:5]]
        print(mask,'mismatches',len(mismatch),mismatch[:5],'total ns',ns,'speed',total/ns,'nodes',sum(r[3] for r in rows))
    print(tag,'done')
if __name__=='__main__':
    main([0,1,2,3],0,128,'screen')
