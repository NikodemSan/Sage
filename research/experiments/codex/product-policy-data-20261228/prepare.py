"""Recover moves from the already acquired T80 frames, verify and encode for learning."""
from pathlib import Path
import os,sys,time,hashlib,json,subprocess
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[k]='1'
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
T=R.parent/'net4-product-t80-data'
H=R.parent/'net4-data-rebuild'/'upstream/data_loader/cpp/lib'
D=R/'private'
import numpy as np, chess, numba, zstandard as zstd
from geometry import attacks,feature,category,PAD,NC
from concurrent.futures import ThreadPoolExecutor
CHECK=(11,35,59,83)
assert __debug__ and sys.version_info[:3]==(3,12,10)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checked(p,h):
    assert sha(p)==h,p.name
    return p
def read(p):
    return json.loads(p.read_bytes())
def put(p,d):
    blob=(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if p.exists():
        assert p.read_bytes()==blob,p.name
    else:
        with p.open('xb') as f:f.write(blob)
A=read(checked(T/'acquired.json','8fd2e402220a5340d1565f2486ac4f591940cadaf30c6b13d160400a26544aa6'))
S=read(checked(T/'selection.json','3be67ec0c7daaff0bd1173344464ad41ec6bbd0a407ca4ea7d2ab41f07d33928'))
assert S['source']==sha(T/'acquired.json') and len(A)==len(S['records'])==96

def sources():
    return {f:sha(R/f) for f in ['PLAN.md','read_moves.cpp','geometry.py','prepare.py','independent.py']}

def build():
    hdr={f:sha(H/f) for f in ['chess.h','binpack.h','arithmetic.h','training_data_entry.h','nodchip.h']}
    assert hdr['chess.h']=='0cfcd2698f1d3b7fcf8e5cd491dab9ddf5f0e92c6d00973fb310619c3b0e17fd'
    assert hdr['binpack.h']=='b7125cce92d3bab79830cd162d7a68fb8984c34d8594e7152c2c50438b0205ee'
    assert not (R/'read_moves.exe').exists()
    flags=['-std=c++20','-O3','-DNDEBUG','-march=native','-fconstexpr-steps=100000000']
    assert subprocess.check_output([sys.executable,'-m','ziglang','version']).strip()==b'0.14.1'
    subprocess.run([sys.executable,'-m','ziglang','c++',*flags,'-I'+str(H),'read_moves.cpp','-o','read_moves.exe'],cwd=R,check=True)
    put(R/'build.json',dict(headers=hdr,compiler='Zig 0.14.1 c++',flags=flags,sources=sources(),
        reader=sha(R/'read_moves.exe'),python=sys.version.split()[0],numpy=np.__version__,chess=chess.__version__,
        numba=numba.__version__,zstandard=zstd.__version__,source=S['source'],selection=sha(T/'selection.json')))

@numba.njit(cache=True,nogil=True)
def encode(rows,menu):
    n=len(rows)
    out=np.zeros((n,80),np.int32)
    short=out.view(np.int16)
    bd=np.full(120,-1,np.int8)
    a=np.empty(240,np.int16)
    mailbox=np.array([21+i%8+10*(i//8) for i in range(64)],np.int64)
    hist=np.zeros(65,np.int64)
    pieces=np.zeros(33,np.int64)
    for i in range(n):
        side=rows[i,39]&1
        for j in range(64):bd[mailbox[j]]=0
        count=0
        for j in range(32):
            p=rows[i,4+j]
            short[i,j]=PAD
            if p!=768:
                assert 0<=p<768 and j==count
                bd[mailbox[p&63]]=1+(p>>6)
                count+=1
        attacks(bd,a)
        for j in range(count):
            sq=rows[i,4+j]&63
            short[i,j]=feature(bd,a,side,sq,mailbox[sq])
        m=0
        for j in range(64):
            code=menu[i,j]
            if code==0:break
            f=code&63
            t=code>>6
            assert 0<=t<64 and f!=t
            fr=mailbox[f]
            to=mailbox[t]
            k=bd[fr]-1-side*6
            assert 0<=k<6 and bd[to]==0
            castle=(k==5 and abs(fr-to)==2)
            cat=category(bd,a,side,fr,to,castle)
            assert 0<=cat<NC
            out[i,16+j]=(cat<<15)|(k<<12)|((f^(side*56))<<6)|(t^(side*56))
            m+=1
        hist[m]+=1
        if m>=2:pieces[count]+=1
    return out,hist,pieces

def example_ids(mask,samples):
    candidates=[]
    for line in samples.read_text().splitlines():
        j,fen,uci,score,result=line.split('\t')
        if mask[int(j)]:candidates.append((int(j),fen,uci))
    assert len(candidates)>=12
    return [candidates[i] for i in np.linspace(0,len(candidates)-1,12,dtype=int)]

def frame(i):
    from independent import verify
    src,sel=A[i],S['records'][i]
    label=sel['id']
    assert label==src['spec']['id']==f't80-{i:02d}'
    parent=T/'private'/label
    save=D/label
    save.mkdir(exist_ok=True)
    out=save/'block.zst'
    rec=save/'record.json'
    if rec.exists():
        done=read(rec)
        checked(out,done['sha'])
        return done
    picked=1<<(16 if i in CHECK else 20)
    indices=np.load(checked(parent/'indices.npy',sel['indices']),allow_pickle=False)[:picked]
    assert len(indices)==picked and sel['count']==src['counts'][1]==3200000
    mask=np.zeros(sel['count'],np.uint8)
    mask[indices]=1
    assert mask.sum()==picked
    mask.tofile(save/'pick.bin')
    raw,original,samples=[checked(parent/f,src[f]) for f in ['frame.binpack','accepted.bin','sample.tsv']]
    menu=save/'legal.bin'
    stat=subprocess.check_output([str(R/'read_moves.exe'),str(raw),str(original),str(save/'pick.bin'),
        str(menu),str(len(mask)),str(picked)])
    decoded,kept,chosen,forced,wide=map(int,stat.split())
    assert [decoded,kept]==src['counts'][:2] and chosen==picked
    rows=np.fromfile(original,'<i2').reshape(-1,40)[mask!=0]
    legal=np.fromfile(menu,'<u2').reshape(-1,64)
    assert len(rows)==len(legal)==picked
    data,hist,pieces=encode(rows,legal)
    assert hist[0]==wide and hist[1]==forced and pieces.sum()==picked-forced-wide
    del rows
    audits=example_ids(mask,samples)
    for j,fen,uci in audits:
        k=int(mask[:j].sum())
        verify(fen,uci,legal[k],data[k])
    del legal
    data=data[data[:,17]!=0]
    count=len(data)
    assert count==pieces.sum()
    blob=zstd.ZstdCompressor(level=1,write_checksum=True).compress(data)
    plain=hashlib.sha256(data).hexdigest()
    out.write_bytes(blob)
    del data,blob
    packed=out.read_bytes()
    assert hashlib.sha256(zstd.ZstdDecompressor().decompress(packed)).hexdigest()==plain
    done=dict(id=label,split='check' if i in CHECK else 'fit',picked=picked,rows=count,forced=forced,
        wide=wide,pieces=pieces.tolist(),menu=hist.tolist(),example_ids=[e[0] for e in audits],
        selected_sha=sha(save/'pick.bin'),menu_sha=sha(menu),source=src['frame.binpack'],
        original=src['accepted.bin'],indices=sel['indices'],sha=hashlib.sha256(packed).hexdigest(),
        length=len(packed),plain=plain)
    put(rec,done)
    return done

def main():
    D.mkdir(exist_ok=True)
    if sys.argv[1:]==['build']:
        build()
        return
    lock=read(R/'build.json')
    assert sources()==lock['sources']
    checked(R/'read_moves.exe',lock['reader'])
    if sys.argv[1:]==['pilot']:
        for i in (11,0):
            d=frame(i)
            print(d['id'],d['rows'],d['forced'],d['wide'],d['length'],flush=True)
        return
    assert sys.argv[1:]==['data']
    start=time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        chunks=[]
        for n,v in enumerate(pool.map(frame,range(96)),1):
            if n%8==0:print(n,v['id'],round(time.monotonic()-start),flush=True)
            chunks.append(v)
    assert len({x['source'] for x in chunks})==96
    meta=dict(lock=sha(R/'build.json'),frames=chunks)
    for tag in ['fit','check']:
        grp=[x for x in chunks if x['split']==tag]
        meta[tag]={k:sum(x[k] for x in grp) for k in ['picked','rows','forced','wide','length']}
        meta[tag]['by_material']=np.sum([x['pieces'] for x in grp],axis=0).tolist()
        meta[tag]['by_count']=np.sum([x['menu'] for x in grp],axis=0).tolist()
        print(tag,meta[tag]['rows'],flush=True)
    put(R/'data.json',meta)
if __name__=='__main__':main()
