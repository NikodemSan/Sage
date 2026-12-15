"""Independent per-row validation with external test-set quarantine."""
import numpy as np, json,hashlib,time,chess
from numba import njit
from pathlib import Path
from calibrate import dt
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&((1<<64)-1)
    x=((x^(x>>27))*0x94d049bb133111eb)&((1<<64)-1)
    return x^(x>>31)
def key(fen):
    b=chess.Board(fen)
    h=mix(1234567+int(not b.turn))
    for sq,p in b.piece_map().items():
        h^=mix(0x987654321+(p.piece_type-1+6*int(not p.color))*64+sq)
    return mix(h)
@njit
def check(rows,exclude):
    collisions=np.zeros(len(exclude),np.bool_)
    for r in rows:
        w=0
        b=0
        prev=-1
        n=0
        for p in r['pcs']:
            if p==768:
                prev=64
                continue
            sq=p%64
            assert p<768 and sq>prev
            prev=sq
            n+=1
            if p//64==5:
                w+=1
                assert sq==r['kings'][0]
            if p//64==11:
                b+=1
                assert sq==r['kings'][1]
            if (p//64)%6==0:assert 8<=sq<56
        assert n>=5 and w==1 and b==1
        assert r['stm']<2 and -1<=r['result']<=1 and -3000<=r['score']<=3000 and r['ply']>=12
        k=r['key']
        j=np.int64(k&np.uint64(len(exclude)-1))
        while exclude[j]:
            if exclude[j]==k:
                collisions[j]=True
                break
            j=(j+1)&(len(exclude)-1)
    return np.where(collisions)[0]
def wait(p):
    start=time.time()
    while not p.exists():
        if time.time()-start>800:raise TimeoutError(p)
        time.sleep(5)
    return json.loads(p.read_bytes())
if __name__=='__main__':
    ext=[r for r in wait(Path('external.json'))['positions'] if r['quiet']]
    v=np.fromfile('data/3-00.bin',dt)
    keys=set(map(int,v['key']))
    assert len(keys)==262144
    for q in Path('data/3-00.tsv').read_text().splitlines()[:3]:
        assert key(q.split('\t')[1]) in keys
    blocked=set()
    for r in ext:
        k=key(r['fen'])
        if k in keys: blocked.add(k)
        keys.add(k)
    table=np.zeros(2**20,np.uint64)
    for k in keys:
        j=k&(len(table)-1)
        while table[j]:j=(j+1)&(len(table)-1)
        table[j]=k
    assert len(check(v,np.zeros(2,np.uint64)))==0
    checked={}
    for k in range(0,96,4):
        for i in range(3):
            name=f'{i}-{k:02}'
            m=wait(Path('data')/(name+'.json'))
            p=Path('data')/m['file']
            rows=np.fromfile(p,dt)
            assert len(rows)==m['count'] and hashlib.sha256(rows).hexdigest()==m['sha256']
            hits=set(map(int,table[check(rows,table)]))
            assert not hits.intersection(set(map(int,v['key'])))
            blocked.update(hits)
            checked[name]=m['sha256']
            del rows
            print(name,len(hits),flush=True)
    manifest=wait(Path('data/manifest.json'))
    assert sha('data/3-00.bin')==manifest['validation']['sha256']
    assert checked=={Path(m['file']).stem:m['sha256'] for m in manifest['train']}
    clean=[r for r in ext if key(r['fen']) not in blocked]
    assert len(clean)>500
    Path('test.json').write_text(json.dumps(clean))
    report=dict(manifest=sha('data/manifest.json'),test=sha('test.json'),train=manifest['positions'],validation=len(v),
                candidates=len(ext),excluded=len(ext)-len(clean),test_rows=len(clean),train_val_overlap=0)
    Path('audit.json').write_text(json.dumps(report,indent=2))
    print(report)
