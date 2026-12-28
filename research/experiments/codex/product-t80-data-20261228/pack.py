"""Preserve original examples and the student objective, change one data stream."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from classify import (HERE, PRIVATE, PREV, prior, old, np, TAKE, N, raw, checked, sha, put, read, background)
import hashlib
import zstandard as zstd

BLOCKS=PRIVATE/'blocks'
M=read(checked(prior.OLD/'data/manifest.json',prior.MANIFEST))
OLD_BLOCKS=read(checked(prior.MODEL/'fast/blocks.json',old.BLOCKS))
RATIO=old.scores['t80']['multiplier']/old.scores['original']['multiplier']

def digest(a):
    return hashlib.sha256(a).hexdigest()

def packed(rec):
    b=(BLOCKS/rec['file']).read_bytes()
    assert len(b)==rec['length'] and digest(b)==rec['zip']
    plain=zstd.ZstdDecompressor().decompress(b,max_output_size=rec['size'])
    assert len(plain)==rec['size'] and digest(plain)==rec['plain']
    return np.frombuffer(plain,dtype='<i2').reshape(-1,36)

def create(out,i):
    fn=f't80-{i:02}.bin'
    # The original trainer multiplies int16 scores by 0.32 at unpack time.
    a=out.view('<i2').reshape(-1,40)
    assert len(a)==TAKE and np.array_equal(a[:,36],out['score'])
    y=a[:,36].astype('f8')*RATIO
    a[:,36]=np.rint(y).astype('<i2')
    assert np.max(abs(a[:,36]-y))<=.5 and np.max(abs(a[:,36].astype('i4')))<3300
    data=np.ascontiguousarray(a[:,4:])
    blob=zstd.ZstdCompressor(level=1,write_checksum=True).compress(data)
    stamp=digest(blob)
    file=BLOCKS/(fn+'.zst')
    if file.exists():
        checked(file,stamp)
    else:
        tmp=BLOCKS/(fn+'.tmp')
        tmp.write_bytes(blob)
        tmp.rename(file)
    full=digest(out)
    item=dict(file=file.name,source=full,length=len(blob),size=data.nbytes,zip=stamp,plain=digest(data))
    del blob
    assert np.array_equal(packed(item),data)
    n=np.count_nonzero(data[:,:32]!=768,axis=1)
    result=data[:,35]>>8
    assert np.array_equal(result,out['result']) and np.array_equal(data[:,35]&255,out['stm'])
    corr=float(np.mean(result.astype('i4')*data[:,32]))
    assert corr>0
    stats=dict(file=fn,count=len(data),sha256=full,material=np.bincount(n,minlength=33).tolist(),
               result_ldw=np.bincount(result+1,minlength=3).tolist(),black=int(out['stm'].sum()),
               mean_result_score=corr,mid=int(np.sum((n>=21)&(n<=28))),
               mid_close=int(np.sum((n>=21)&(n<=28)&(np.abs(data[:,32])*.32<=100))))
    return item,stats

def pack(selection,recs):
    BLOCKS.mkdir(exist_ok=True)
    assert len(selection['records'])==len(recs)==N
    new=[]
    out=np.empty(TAKE,dtype=prior.binary_format())
    fill=0
    for r,row in zip(recs,selection['records'],strict=True):
        assert r['spec']['id']==row['id']
        ix=np.load(checked(PRIVATE/row['id']/'indices.npy',row['indices']),allow_pickle=False)
        mask=np.fromfile(checked(PRIVATE/row['id']/'status.bin',row['status']),'u1')
        assert len(ix)==row['selected'] and not mask[ix].any()
        assert int(np.count_nonzero(np.bincount(ix)))==len(ix)
        rows=raw(r)
        start=0
        while start<len(ix):
            size=min(TAKE-fill,len(ix)-start)
            # Bound peak memory during the gather.
            for j in range(0,size,262144):
                k=min(size,j+262144)
                out[fill+j:fill+k]=rows[ix[start+j:start+k]]
            fill+=size
            start+=size
            if fill==TAKE:
                new.append(create(out,len(new)))
                fill=0
                if len(new)%16==0:print('Verified blocks',len(new),flush=True)
        del rows,ix,mask
    assert fill==0 and len(new)==N
    return new

def combine(new):
    byname={r['file']:r for r in M['train']}
    assert len(byname)==len(OLD_BLOCKS)==288
    selected=[f'{s}-{j:02}.bin' for j in range(N) if j%3!=2 for s in range(3)]
    assert len(selected)==len(set(selected))==2*N
    train=[]
    blocks={}
    for j in range(N):
        for stream in range(3):
            if stream<2:
                name=selected[j*2+stream]
                item=OLD_BLOCKS[name]
                original=byname[name]
            else:
                item,original=new[j]
                name=original['file']
            slot=f'{stream}-{j:02}.bin'
            assert item['source']==original['sha256'] and original['count']==TAKE
            assert item['file']==name+'.zst' and slot not in blocks
            blocks[slot]=item
            train.append(dict(file=slot,source=name,count=TAKE,sha256=original['sha256']))
    assert len({v['plain'] for v in blocks.values()})==len(train)==288
    assert all(sum(x['source'].startswith(f'{s}-') for x in train)==64 for s in range(3))
    assert sum(x['source'].startswith('t80-') for x in train)==N
    assert sum(x['count'] for x in train)==M['positions']==811597824
    put(HERE/'blocks.json',blocks)
    put(HERE/'manifest.json',dict(positions=M['positions'],train=train,validation=M['validation'],
        old_manifest=prior.MANIFEST,old_blocks=old.BLOCKS,blocks=sha(HERE/'blocks.json'),
        selection=sha(HERE/'selection.json'),score_ratio=RATIO,score_rounding='nearest even',
        old_factor=.32,t80_factor=.32*RATIO,new_count=TAKE*N,pack=sha(HERE/'pack.py'),
        zstandard=zstd.__version__,numpy=np.__version__,fresh=[x[1] for x in new]))
    print('Ready',sha(HERE/'manifest.json'),sha(HERE/'blocks.json'))
    print({k:sum(x[1][k] for x in new) for k in ('count','black','mid','mid_close')})

if __name__=='__main__':
    assert not sys.argv[1:]
    background()
    s=read(HERE/'selection.json')
    assert s['code']==sha(HERE/'classify.py') and s['source']==sha(HERE/'acquired.json')
    combine(pack(s,read(HERE/'acquired.json')))
