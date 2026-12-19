"""Load and validate a few independent frames. No whole-file download or model usage."""
import os,time,json,random,ctypes,urllib.request,urllib.error,sys
from collections import Counter
from prefix import R,sha,save,read,size,etag,url
import zstandard as z
from format import sorted_candidate,extract
N=16
seed=18121728
header=bytes.fromhex('502a4d1804000000')
S=R/'ranges'
K=4*1024**2
gross=0
def get(a,b):
    global gross
    assert 0<=a<b<=size and 0<b-a<=16*K
    for k in range(3):
        try:
            r=urllib.request.Request(url,headers={'Range':f'bytes={a}-{b-1}','If-Range':etag,'Accept-Encoding':'identity'})
            with urllib.request.urlopen(r,timeout=60) as f:
                assert f.status==206 and f.headers['Content-Range']==f'bytes {a}-{b-1}/{size}',(a,b,f.status)
                assert f.headers['ETag']==etag and int(f.headers['Content-Length'])==b-a
                data=f.read(b-a+1)
            assert len(data)==b-a
            gross+=len(data)
            return data
        except (OSError,urllib.error.URLError) as e:
            if k==2:raise
            print(type(e).__name__,a,b,k,flush=True)
            time.sleep(3)
def span(target):
    end=min(target+16,size)
    begin=end
    buf=b''
    for j in range(5):
        p=max(0,begin-K)
        buf=get(p,begin)+buf
        begin=p
        idx=buf.rfind(header,0,target-p+len(header))
        if idx<0:continue
        start=begin+idx
        s=12+int.from_bytes(buf[idx+8:idx+12],'little')
        assert 12<s<32*1024**2 and start<=target<start+s and start+s<=size
        data=buf[idx:idx+s]
        if start+s>end:data+=get(end,start+s)
        assert len(data)==s
        return start,data
    raise Exception('no header')
def decode(data):
    assert data[:8]==header and len(data)==int.from_bytes(data[8:12],'little')+12
    p=z.get_frame_parameters(data[12:30])
    assert p.has_checksum and p.window_size<=32*1024**2
    return z.ZstdDecompressor().decompress(data[12:],max_output_size=128*1024**2,allow_extra_data=False)
def run():
    rng=random.Random(seed)
    S.mkdir(exist_ok=True)
    totals=Counter()
    est=Counter()
    records=[]
    for i in range(N):
        lo=i*size//N
        hi=(i+1)*size//N
        target=rng.randrange(lo,hi)
        rec=S/f'frame{i}.json'
        path=S/f'frame{i}.zst'
        if not rec.exists():
            start,data=span(target)
            plain=decode(data)
            path.open('xb').write(data)
            save(rec,dict(start=start,offset=target,bytes=len(data),sha256=sha(data),plain=sha(plain),length=len(plain)))
        h=read(rec)
        data=path.read_bytes()
        assert sha(data)==h['sha256'] and target==h['offset'] and h['start']<=target<h['start']+len(data)
        plain=decode(data)
        assert sha(plain)==h['plain']
        c=Counter()
        for line in plain.split(b'\n')[1:-1]:
            obj=json.loads(line)
            e=sorted_candidate(obj,c)
            if e is None:continue
            try:extract(obj,e,c)
            except (ValueError,AssertionError):c['invalid']+=1
        totals.update(c)
        for k,v in c.items():est[k]+=(hi-lo)*v/len(data)
        records.append(dict(frame=i,info=h,counts=dict(c)))
        print(i,h['start'],len(data),c['complete'],c['pair'],c['crowded'],flush=True)
        assert gross<256*1024**2
    print('total',totals,'estimated',{k:round(v) for k,v in est.items()},'wire bytes this pass',gross)
    save(R/'sampled.json',dict(seed=seed,archive=dict(url=url,etag=etag,size=size),raw=dict(totals),est=dict(est),frames=records,
         sources={p:sha((R/p).read_bytes()) for p in ('sample.py','prefix.py','format.py','SAMPLING.md')}))
if __name__=='__main__':
    pid=ctypes.c_void_p(-1)
    assert ctypes.windll.kernel32.SetProcessAffinityMask(pid,1<<10)
    assert ctypes.windll.kernel32.SetPriorityClass(pid,0x4000)
    run()
