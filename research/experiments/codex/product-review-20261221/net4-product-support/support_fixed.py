"""Count real feature activations using only fixed archived inputs."""
from pathlib import Path
import csv,json,hashlib,time,os,sys
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
from compression import zstd
import numba,numpy as np,chess
R=Path(__file__).resolve().parent
D=R.parent
Z=D/'net4-scale812'
O=D/'net4-product-decisions'
read=lambda p:json.loads(p.read_bytes())
digest=lambda x:hashlib.sha256(x).hexdigest()
pins={}
def pin(p,h=None):
    with p.open('rb') as f: got=hashlib.file_digest(f,'sha256').hexdigest()
    assert h is None or got==h,p
    pins[p.relative_to(D).as_posix()]=got
    return p
def textfile(p,x):
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(x,f,indent=1,sort_keys=True,allow_nan=False)
@numba.njit
def count(x):
    n=np.zeros((4,6144),np.int64)
    pop=np.zeros(33,np.int64)
    zones=np.zeros((4,8),np.int64)
    for i in range(len(x)):
        wk=x[i,34]&255
        bk=x[i,34]>>8
        assert 0<=wk<64 and 0<=bk<64 and bk!=wk
        assert (x[i,35]&255)<=1
        w=2*(wk//16)+(wk%8)//4
        b=2*((bk^56)//16)+(bk%8)//4
        a=0
        white=0
        black=0
        for j in range(32):
            p=int(x[i,j])
            if p!=768:
                assert 0<=p<768 and j==a
                if p==320+wk:white+=1
                if p==704+bk:black+=1
                a+=1
        assert 2<=a<=32 and white==1 and black==1
        pop[a]+=1
        band=0 if a<=8 else (1 if a<=20 else (2 if a<=28 else 3))
        zones[band,w]+=1
        zones[band,b]+=1
        for j in range(a):
            p=int(x[i,j])
            n[band,768*w+p]+=1
            n[band,768*b+(((p+384)%768)^56)]+=1
    return n,pop,zones
def encode(b):
    out=set()
    for view in (True,False):
        sq=b.king(view)
        rank=chess.square_rank(sq)
        off=((rank if view else 7-rank)//2*2+int(chess.square_file(sq)>=4))*768
        for loc,p in b.piece_map().items():
            who=(0 if p.color==view else 6)+(p.piece_type-1)
            out.add((int(view),off+who*64+(loc if view else chess.square_mirror(loc))))
    assert len(out)==2*chess.popcount(b.occupied)
    return out
def check(x):
    sampled=np.ascontiguousarray(x[::11003])
    tots=np.zeros((4,6144),np.int64)
    for row in sampled:
        board=chess.Board(None)
        for p in row[:32].tolist():
            if p==768:break
            board.set_piece_at(p%64,chess.Piece((p//64)%6+1,p<384))
        board.turn=not bool(row[35]&255)
        size=chess.popcount(board.occupied)
        assert size==(row[:32]!=768).sum()
        for v,k in encode(board):tots[np.searchsorted([8,20,28],size),k]+=1
    assert np.array_equal(tots,count(sampled)[0])
    return len(sampled)
def saved(q,**items):
    if q.exists():
        with np.load(q,allow_pickle=False) as inp:
            assert set(inp.files)==set(items)
            assert all(np.array_equal(inp[v],items[v]) for v in inp.files)
    else:
        with q.open('xb') as f:np.savez_compressed(f,**items)
def data():
    manifest=read(pin(Z/'data/manifest.json','da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'))
    records=read(pin(D/'net4-product1024/fast/blocks.json','5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d'))
    pin(D/'net4-product1024/fast/sparse.cu','0cf3073a13886f8cf3a14b89a9fb10bba070081aee6b9a63bc81ff1a262714fe')
    files={r['file']:r for r in manifest['train']}
    assert len(files)==288 and manifest['positions']==811597824
    counts=[]; names=[]; probes=0
    for j in [23,71]:
        for stream in range(3):
            k=f'{stream}-{j}.bin'
            rec=records[k]
            z=Z/'fast/blocks'/rec['file']
            buf=z.read_bytes()
            assert len(buf)==rec['length'] and digest(buf)==rec['zip']
            pins[z.relative_to(D).as_posix()]=rec['zip']
            assert rec['source']==files[k]['sha256']
            raw=zstd.decompress(buf)
            assert len(raw)==rec['size'] and digest(raw)==rec['plain']
            x=np.frombuffer(raw,dtype='<i2').reshape(-1,36)
            assert len(x)==files[k]['count']==2818048
            n,pop,zones=count(x)
            probes+=check(x)
            assert pop.sum()==len(x) and zones.sum()==2*len(x)
            assert 2*(pop@np.arange(33))==n.sum()
            names.append(k)
            counts.append((n,pop,zones))
            del raw,x,buf
    ar,pc,kings=map(np.stack,zip(*counts))
    assert pc.sum()*48==manifest['positions']
    q=R/'sample.npz'
    saved(q,shards=names,counts=ar,population=pc,kings=kings)
    pin(q)
    return ar,pc,kings,names,probes
def call_ids():
    v=read(pin(O/'verified.json','361c7618d5399906d0ba25607a9ed270707fcad2a0851754b8f6d50fcfeec595'))
    items=read(pin(O/'decisions.json',v['sha']))
    replays=pin(O/'replays.tsv','fa19b2831bae6dc35ca0f25aadf7b82d2cfeaf7e0097a0f7d528ea7853c29d46')
    with replays.open() as f:
        persist={(int(r['round']),int(r['ply'])):r['fen'] for r in csv.DictReader(f,delimiter='\t')
                 if r['role']=='event' and r['status']=='verified' and r['recovered']=='False'}
    assert len(persist)==51 and len(items)==20648
    ix=np.zeros((len(items),6),np.int32)
    sets={k:[] for k in ('root','played','nominated','added','different','any')}
    for j,r in enumerate(items):
        d=r['decision']
        key=(r['round'],d['ply'])
        is_p=key in persist
        if is_p:assert persist[key]==d['fen'] and r['primary']
        ix[j]=(*key,d['pc'],r['primary'],is_p,not r['agreement'])
        assert d['eligible'] and (r['alt']==d['move'])==r['agreement']
        b=chess.Board(d['fen'])
        assert chess.popcount(b.occupied)==d['pc']
        rt=encode(b)
        b.push_uci(d['move'])
        a=encode(b)
        b.pop()
        if r['agreement']:c=a
        else:
            b.push_uci(r['alt'])
            c=encode(b)
        for k,ids in zip(sets,(rt,a,c,(a|c)-rt,a^c,rt|a|c),strict=True):
            sets[k].append(np.array([u for _,u in sorted(ids)],np.int16))
    assert len(set(map(tuple,ix[:,:2])))==20648
    assert list(ix[:,3:].sum(0))==[100,51,8738]
    t={'calls':ix,'columns':['round','ply','pieces','primary','persistent','disagreement']}
    for k,l in sets.items():
        t[k]=np.concatenate(l)
        t[k+'_start']=np.cumsum([0]+[len(z) for z in l])
    q=R/'calls.npz'
    saved(q,**t)
    pin(q)
    return t
def analyze(t,ar):
    y=t['calls'];pc=y[:,2]
    flag=y[:,3]==1;pers=y[:,4]==1;dis=y[:,5]==1
    assert np.all(dis[flag])
    bands=np.searchsorted([8,20,28],pc)
    contrast=(bands==2)
    panels={'all':pc>0,'events':flag,'persist':pers,'disagreed':dis,
            '21-28':contrast,'events21':flag&contrast,'persist21':pers&contrast,
            'other21':dis&contrast&~pers,'unflagged21':dis&contrast&~flag,
            '29-32':pc>=29,'9-20':bands==1,'2-8':bands==0}
    by_band=ar.sum(0)
    flat=by_band.sum(0)
    idx=np.arange(6144)
    totals={'full':flat*48,'first':ar[:3].sum((0,1))*96,'second':ar[3:].sum((0,1))*96,
       'shared':flat.reshape(8,768).sum(0)[idx%768]*48,
       'mirrored':(flat+flat[((idx//768)^1)*768+((idx%768)^7)])*48,
       'by_phase':by_band*48}
    result={}
    for group,n in totals.items():
        report={}
        for kind in ('root','played','nominated','added','different','any') if group=='full' else ('any','different'):
            col=t[kind];start=t[kind+'_start'];size=np.diff(start)
            value=n[col] if n.ndim==1 else n[np.repeat(bands,size),col]
            tab=report[kind]={}
            for lim in (0,1000,10000,100000):
                hits=np.diff(np.r_[np.int64(0),np.cumsum(value<=lim)][start])
                assert hits.sum()==np.count_nonzero(value<=lim) and np.all((hits>=0)&(hits<=size))
                by_panel=tab[str(lim)]={}
                for k,subset in panels.items():
                    sel=(size>0)&subset
                    present=int(np.count_nonzero(sel&(hits>0)))
                    by_panel[k]=[present,int(sel.sum()),int(hits[sel].sum()),int(size[sel].sum())]
        result[group]=report
    a,b=[result['full']['any']['10000'][k] for k in ('persist21','other21')]
    return result,a[0]*4>=a[1] and a[0]*b[1]>=2*a[1]*b[0]
def main():
    now=time.process_time()
    pin(R/'PLAN.md','d04c6c853810ca940e4b0a54dbe1992619dcd35b62aaffe04f0f9ccf1b09dd85')
    pin(Path(__file__))
    ar,pc,kings,names,tests=data()
    t=call_ids()
    results,ok=analyze(t,ar)
    freq=ar.sum((0,1))
    out=dict(files=pins,shards=names,verified=tests,pc=pc.sum(0).tolist(),kings=kings.sum(0).tolist(),
        rowcounts={k:int((freq*48<=k).sum()) for k in (0,1000,10000,100000)},
        columns=['calls with a hit','calls activating this set','feature hits','feature occurrences'],
        coverage=results,revisit=ok,cpu_seconds=time.process_time()-now,
        python=sys.version,numpy=np.__version__,chess=chess.__version__,numba=numba.__version__)
    textfile(R/'report.json',out)
    print(out['verified'],out['cpu_seconds'],out['rowcounts'],ok)
    print(results['full']['any']['10000'])
if __name__=='__main__':
    assert __debug__
    main()
