"""Allocate independent TWIC 1607-08 openings for validation. Run from the original folder."""
import chess,chess.engine,chess.pgn,ctypes,subprocess,random,time,hashlib,json,io,re,zipfile,shutil
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from itertools import islice
D=Path(__file__).resolve().parent
R=D.parent
SF=R/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
J=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
key=lambda f:' '.join(f.split()[:4])
SEED=30122611
PREV=D/'previous.json'
INPUTS={'twic1607g.zip': 'a0f6138aa9fa6f827515d79eaa9fb1222d7eba75282d861a4de4164138f00e62', 'twic1608g.zip': 'd27ffd911f1419eb6ffc277840f472b174b9e543c65a9f3c163090e489141b38'}

def exclude():
    assert sha(PREV)=='7ffb8b5a303b5223ab61314505eedfcb9d0066acbd882e8bea8fb8a9292fdecd'
    x=set(J(PREV)['excluded'])
    assert len(x)==10539
    return x
def games():
    src=J(D/'sources.json')
    assert set(src)==set(INPUTS)
    order=[]
    for f,h in INPUTS.items():
        assert sha(D/f)==h==src[f]['sha256']
        with zipfile.ZipFile(D/f) as z:
            rows=z.read(src[f]['pgn']).decode('latin-1').split('[Event ')[1:]
        for i,txt in enumerate(rows):
            order.append((f[4:8],i+1,'[Event '+txt))
    assert len(order)==16842
    random.Random(SEED).shuffle(order)
    return order
def stream(order,seen,balanced):
    for issue,i,txt in order:
        s=io.StringIO(txt)
        h=chess.pgn.read_headers(s)
        if not h:continue
        code=h.get('ECO','')
        if not re.fullmatch('[A-E][0-9]{2}',code) or 'FEN' in h or h.get('Variant','Standard') not in ('Standard','Chess'):continue
        elo=[int(h[t]) if h.get(t,'').isdigit() else 0 for t in ['WhiteElo','BlackElo']]
        if balanced and min(elo)<2250:continue
        s.seek(0)
        game=chess.pgn.read_game(s)
        moves=list(islice(game.mainline_moves(),16))
        if len(moves)!=16 or game.errors:continue
        b=chess.Board()
        san=[]
        for m in moves:
            san.append(b.san(m))
            b.push(m)
        k=key(b.fen())
        if k in seen or not b.is_valid() or b.is_check() or b.is_game_over(claim_draw=True) or b.legal_moves.count()<2:continue
        seen.add(k)
        yield dict(issue=issue,game=i,code=code,elo=elo,fen=b.fen(),san=' '.join(san),selected=False)
def grade(e,rows,balanced):
    for r in rows:
        b=chess.Board(r['fen'])
        if balanced:
            info=e.analyse(b,chess.engine.Limit(depth=16),game=object())
            assert info['depth']==16 and not info.get('upperbound') and not info.get('lowerbound')
            r['cp']=info['score'].white().score(mate_score=30000)
            r['d16nodes']=info['nodes']
def accept(r,balanced):
    x=r.get('cp')
    if x is None:return False
    if balanced:return min(r['elo'])>=2250 and abs(x)<=35
    raise ValueError('confirmation panel only')
def select(tag,n,maxeco,order,seen,engines,pool):
    assert tag=='confirmation'
    balanced=True
    start=time.monotonic()
    excluded=sorted(seen)
    candidates=stream(order,seen,balanced)
    counts=Counter()
    lines=[]
    audit=[]
    while len(lines)<n:
        rows=list(islice(candidates,60 if balanced else 180))
        if not rows:break
        tasks=[pool.submit(grade,e,rows[i::6],balanced) for i,e in enumerate(engines)]
        for job in tasks:job.result()
        audit.extend(rows)
        for r in rows:
            eco=r['code']
            if len(lines)<n and counts[eco]<maxeco and accept(r,balanced):
                r['selected']=True
                counts[eco]+=1
                lines.append((f"{eco}-twic{r['issue']}-{r['game']}",r['san']))
        print(tag,len(lines),len(audit),len(counts),round(time.monotonic()-start,2),flush=True)
    p=D/tag
    p.mkdir()
    out=dict(question=tag,seed=SEED,twic=INPUTS,sf=sha(SF),prior=sha(PREV),
             excluded=excluded,audit=audit,cpus=[0,2,4,6,8,10],threads=1,hash_mib=32)
    with (p/'opening-audit.json').open('x',encoding='utf8') as w:json.dump(out,w,indent=1)
    assert len(lines)==n,(len(lines),n)
    with (p/'openings.py').open('x',encoding='utf8',newline='\n') as w:w.write("LINES = (\n"+''.join(f"    {x!r},\n" for x in lines)+")\n")
    shutil.copyfile(__file__,p/'select_starts.py')
def main():
    assert not (D/'confirmation').exists() and not (D/'transfer').exists()
    assert sha(SF)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
    order=games()
    seen=exclude()
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    get=kernel.GetProcessAffinityMask
    setmask=kernel.SetProcessAffinityMask
    get.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    setmask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
    mask=ctypes.c_size_t()
    system=ctypes.c_size_t()
    assert get(-1,ctypes.byref(mask),ctypes.byref(system))
    with ExitStack() as stack:
        engines=[]
        for cpu in (0,2,4,6,8,10):
            assert mask.value&(1<<cpu)
            assert setmask(-1,1<<cpu)
            try:e=stack.enter_context(chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS))
            finally:assert setmask(-1,mask.value)
            assert 'Stockfish 18' in e.id['name']
            e.configure({'Threads':1,'Hash':32})
            submask=ctypes.c_size_t()
            kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32]
            kernel.OpenProcess.restype=ctypes.c_void_p
            handle=kernel.OpenProcess(0x400,False,e.transport.get_pid())
            assert handle
            try:
                assert get(handle,ctypes.byref(submask),ctypes.byref(system)) and submask.value==1<<cpu
            finally:kernel.CloseHandle(ctypes.c_void_p(handle))
            engines.append(e)
        pool=stack.enter_context(ThreadPoolExecutor(6))
        select('confirmation',180,3,order,seen,engines,pool)
if __name__=='__main__':main()
