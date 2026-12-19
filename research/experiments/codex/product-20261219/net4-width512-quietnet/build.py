import ctypes,sys,os,json,subprocess,hashlib,random
from multiprocessing import Pool
from pathlib import Path
import numpy as np,chess
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
D=Path('../net4-data-rebuild/raw')
def verify(f,n):
    assert f.stat().st_size==192*n
    a=np.memmap(f,mode='r',dtype='<u2',shape=(n,96))
    assert (a[:,:32]<=768).all() and (a[:,32]>0).all() and (a[:,33]>0).all()
    assert (a[:,32:]<24576).all()
    rows=f.with_suffix('.tsv').read_text().splitlines()
    assert len(rows)==n//8192
    for row in rows:
        k,fen,u=row.split('\t')
        b=chess.Board(fen)
        mirror=0 if b.turn else 56
        pieces=sorted(((p.piece_type-1)+6*(p.color!=b.turn))*64+(s^mirror) for s,p in b.piece_map().items())
        assert b.is_valid() and not b.is_check() and len(pieces)>=14
        assert list(a[int(k),:32])==sorted(pieces,key=lambda j:j%64)+[768]*(32-len(pieces))
        action=lambda m: ((b.piece_type_at(m.from_square)-1)*64+(m.from_square^mirror))*64+(m.to_square^mirror)
        moves=[action(m) for m in b.legal_moves if not b.is_capture(m) and not m.promotion]
        assert action(b.parse_uci(u))==a[int(k),32]
        assert sorted(moves)==sorted(x for x in a[int(k),32:] if x)
    return len(rows)
def build(lane):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),1<<(lane*2))
    ans={}
    for j,id in enumerate(ids):
        if j%6!=lane:continue
        raw=D/(id+'.binpack')
        info=json.loads(raw.with_suffix('.json').read_bytes())
        assert sha(raw)==info['sha256'] and info['rev']=='1e095a758c630bc58d0b6dac4da44fcd38ac89c2'
        dest=Path(id+'.bin')
        n=32768 if id.endswith('00') else 1048576
        if not dest.exists():
            t=Path(id+'.temp')
            r=subprocess.run(['extract.exe',str(raw),str(t),str(dest.with_suffix('.tsv')),str(n)],text=True,capture_output=True)
            assert r.returncode==0,(id,r.returncode,r.stdout,r.stderr)
            dest.with_suffix('.out').write_text(r.stdout)
            t.rename(dest)
        seen,kept,fail=map(int,dest.with_suffix('.out').read_text().split())
        assert kept==n and not fail
        count=verify(dest,n)
        ans[id]=dict(src=info,n=n,seen=seen,checks=count,hash=sha(dest),tsv=sha(dest.with_suffix('.tsv')))
        print(id,seen,n,count,flush=True)
    return ans
ids=[f'{i}-{j:02}' for j in [0,4,16,28,40,52,64,76,88] for i in range(3)]
if __name__=='__main__':
    with Pool(6) as p:res={k:v for a in p.map(build,range(6)) for k,v in a.items()}
    assert len(res)==27
    Path('data.json').write_text(json.dumps(dict(data=res,files={f:sha(f) for f in ['build.py','extract.cpp','extract.exe','PLAN.md']},chess=chess.__version__,np=np.__version__),indent=1))
    print('Verified',sum(r['n'] for r in res.values()),sum(r['checks'] for r in res.values()),flush=True)
