"""Size and quality threshold of an offline table. Phase 1, no game inputs."""
from pathlib import Path
import hashlib,os,time,sys,json,ctypes,math
from concurrent.futures import ProcessPoolExecutor
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMBA_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
import zstandard as z
R=Path(__file__).resolve().parent
D=R.parent
P=D/'net4-sibling-source/pilot'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
digest=lambda b:hashlib.sha256(b).hexdigest()
read=lambda f:json.loads(f.read_bytes())
def save(f,d):
    with f.open('x',encoding='utf8',newline='\n') as s:
        json.dump(d,s,indent=1,sort_keys=True,allow_nan=False)
        s.write('\n')
source=P/'sources.json'
assert __debug__ and sha(source)=='157e8e8a46211425a060329a8a09be25cbcab773665d695874da4e27ec2bf86c'
sources=read(source)
size=22553228074
header=bytes.fromhex('502a4d1804000000')
def unpack(i):
    m=sources[i]
    data=(P/f'frames/{i:03d}.zst').read_bytes()
    assert len(data)==m['archive']['bytes'] and digest(data)==m['archive']['sha256']
    assert m['archive']['task']['i']==i and data[:8]==header and len(data)==int.from_bytes(data[8:12],'little')+12
    assert z.get_frame_parameters(data[12:30]).has_checksum
    plain=z.ZstdDecompressor().decompress(data[12:],max_output_size=128*1024**2,allow_extra_data=False)
    assert digest(plain)==m['plain'] and len(plain)==m['plain_bytes']
    lines=plain.split(b'\n')[1:-1]
    assert len(lines)==m['counts']['complete']
    return lines
def pin(lane):
    win=ctypes.windll.kernel32
    assert win.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*lane)))
    assert win.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
def pick(rec):
    best=None
    for e in rec['evals']:
        k,d=e['knodes'],e['depth']
        if k<3000 or d<25 or not e['pvs']:continue
        top=e['pvs'][0]
        if abs(top.get('cp',1000000))>120 or not top.get('line'):continue
        if best is None or (k,d)>best[:2]:best=(k,d,top['line'].split(' ',1)[0],top['cp'])
    return best
other=b'12345678/'
def screen(raw):
    if not raw.startswith(b'{"fen":"'):raise ValueError(str(raw[:24]))
    f=raw[8:raw.index(b' ',8)]
    return len(f.translate(None,other))>=26
def worker(lane):
    pin(lane)
    res=[]
    for i in range(lane,len(sources),6):
        lines=unpack(i)
        ranks=[]
        pc=0
        for j,raw in enumerate(lines):
            gets=screen(raw)
            if j%127==0:
                rec=json.loads(raw)
                assert gets==(sum(c.isalpha() for c in rec['fen'].split(' ',1)[0])>=26)
            if not gets:continue
            pc+=1
            selection=pick(json.loads(raw))
            if selection is not None:ranks.append(selection[:2])
        ranks.sort(reverse=True)
        name=f'ranks/{i:03d}.json'
        save(R/name,ranks)
        res.append(dict(i=i,rows=len(lines),crowded=pc,eligible=len(ranks),path=name,sha=sha(R/name)))
        del lines
    return res
def main():
    t=time.perf_counter()
    assert not (R/'threshold.json').exists() and not (R/'ranks').exists()
    (R/'ranks').mkdir()
    with ProcessPoolExecutor(max_workers=6) as pool:
        frames=sorted((r for rows in pool.map(worker,range(6)) for r in rows),key=lambda x:x['i'])
    assert [f['i'] for f in frames]==list(range(256))
    total=sum(f['rows'] for f in frames)
    assert total==31215132
    quota=1750000*total//418700000
    assert quota>0
    ranks=[]
    for r in frames:ranks.extend(tuple(k) for k in read(R/r['path']))
    ranks.sort(reverse=True)
    boundary=ranks[quota] if len(ranks)>quota else (0,0)
    kept=sum(k>boundary for k in ranks)
    assert kept<=quota
    pins={v.relative_to(D).as_posix():sha(v) for v in [source,Path(__file__),R/'PLAN.md',D/'sage-public-research/research/competition/rules.md']}
    meta=dict(sources=pins,rows=total,crowded=sum(f['crowded'] for f in frames),eligible=len(ranks),
        quota=quota,strictly_above=boundary,kept=kept,expanded=kept*418700000/total,
        env=dict(python=sys.version,zstandard=z.__version__),seconds=time.perf_counter()-t)
    print(meta,flush=True)
    save(R/'threshold.json',dict(meta=meta,frames=frames))
    print(sha(R/'threshold.json'))
if __name__=='__main__':main()
