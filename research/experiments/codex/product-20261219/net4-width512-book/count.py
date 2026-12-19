from pathlib import Path
import re,chess,zipfile,hashlib,ctypes,array,sys,json
from collections import Counter
from multiprocessing import Pool
def h(b):
    k=b._transposition_key()
    return hash((*k[:-1],k[-1] if k[-1]!=None else -1))
def process(i):
    ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.windll.kernel32.GetCurrentProcess(),1<<(2*i))
    stats=Counter()
    with open(f'part{i}.txt','rb') as g,open(f'sig{i}.bin','xb') as z:
        for s in g:
            b=chess.Board()
            stats['games']+=1
            seen=set()
            a=array.array('q')
            for j,u in enumerate(s.decode().split()[:40]):
                if u in ('1-0','0-1','1/2-1/2','*'):break
                key=h(b) if j>=16 else None
                try:b.push_san(u)
                except ValueError:
                    stats['errors']+=1
                    break
                if key!=None and key not in seen:
                    seen.add(key)
                    a.append(key)
            a.tofile(z)
    return stats
if __name__=='__main__':
    src=Path('elite.zip')
    print(hashlib.sha256(src.read_bytes()).hexdigest(),flush=True)
    parts=[open(f'part{i}.txt','wb') for i in range(6)]
    with zipfile.ZipFile(src) as z:
        data=z.read('lichess_elite_2025-04.pgn').replace(b'\r',b'')
        for i,g in enumerate(data.split(b'[Event "')[1:]):
            m=g.split(b'\n\n',1)[1].strip()
            assert m.startswith(b'1.') or m in (b'0-1',b'1-0',b'1/2-1/2',b'*')
            parts[i%6].write(re.sub(rb'\d+\.\s+',b'',m[:500]).replace(b'\n',b' ')+b'\n')
    for f in parts:f.close()
    del data
    with Pool(6) as pool:print(sum(pool.map(process,range(6)),Counter()),flush=True)

