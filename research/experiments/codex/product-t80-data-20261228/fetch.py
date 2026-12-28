"""Freeze disjoint T80 byte ranges. No jobs launched without --fetch."""
import ctypes as c
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

assert __debug__ and sys.version_info[:3]==(3,12,10)
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
AUDIT=BASE/'net4-teacher-audit'
PREV=BASE/'net4-teacher-train'
PRIVATE=HERE/'private'
CAP=3200000
TAKE=2818048
WIDTH=24*1024**2
N=96
SEED=28122611

def verify(p,digest):
    with p.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==digest,p.name
    return p

verify(AUDIT/'paths.py','549caafa31ec9600c7a29abe04c5310e80734448f4734985ecb1d8845293afbf')
verify(AUDIT/'acquire.py','6788ae2aee54983c2397cc14a0711294de3a5b485004f56b677d3f95681fd32c')
sys.path.insert(0,str(AUDIT))
import paths as prior
import acquire as earlier
from paths import sha, read, put, checked
assert Path(prior.__file__).resolve().parent==Path(earlier.__file__).resolve().parent==AUDIT
checked(prior.BASE/'probe.exe',prior.PROBE)
checked(prior.BASE/'probe.cpp','ecef36406f6baa271a6e9477ed74944f70f5fd24f500b03c0ec67fce9d452ce4')

def ranges():
    f=prior.summary()[prior.NAMES[3]]
    source=f['rfilename']
    size=f['size']
    assert source=='test80-2022-08-aug-16tb7p.v6-dd.min.binpack' and size==10809713086
    previous=read(checked(PREV/'ranges.json','d84e30c06e8af413a95721e757aa31c7b5bb88f55341f46dee2788242e2fb233'))
    previous+=read(checked(AUDIT/'ranges.json','cb4caf07f3de75df6a737713c4114c8b38dedb605d016d79d82ce7d3893bb8e6'))
    old=[(x['start'],x['stop_exclusive']) for x in previous if x['source']==source]
    assert len(old)==48 and TAKE*N==270532608
    res=[]
    for i in range(N):
        lo=i*size//N
        hi=(i+1)*size//N
        centre=(lo+hi-WIDTH)//2
        for shift in sorted(range(-64,65),key=abs):
            start=centre+shift*1024**2
            stop=start+WIDTH
            if lo<=start<stop<=hi and all(stop<=a or start>=b for a,b in old):
                break
        else:
            raise ValueError('no disjoint range')
        old.append((start,stop))
        res.append(dict(arm='t80-mix',i=i,id=f't80-{i:02}',source=source,size=size,rev=prior.REV,
                        start=start,stop_exclusive=stop,cap=CAP))
    return res

def obtain(x):
    r=earlier.acquire(x)
    assert r['spec']==x
    assert len(r['counts'])==7 and sum(r['counts'][1:])==r['counts'][0] and not r['counts'][-1]
    assert x['start']<=r['aligned_start']<r['aligned_stop']<=x['stop_exclusive']
    return r

def background():
    k=c.WinDLL('kernel32')
    assert k.SetPriorityClass(c.c_void_p(-1),0x4000) # below normal
    assert k.SetProcessAffinityMask(c.c_void_p(-1),c.c_size_t(1<<8))

def run():
    rs=ranges()
    put(HERE/'ranges.json',rs)
    if sys.argv[1:]==['--fetch']:
        assert shutil.disk_usage(HERE).free>45*2**30
        background()
        earlier.WIDTH=WIDTH
        earlier.LIMIT=CAP
        earlier.AREA=PRIVATE
        earlier.check_output=lambda *a,**kw: subprocess.check_output(
            *a,**kw,creationflags=subprocess.CREATE_NO_WINDOW)
        with ThreadPoolExecutor(2) as pool:
            recs=list(pool.map(obtain,rs))
        put(HERE/'acquired.json',recs)
        print('Acquired',len(recs),sum(x['counts'][1] for x in recs),sha(HERE/'acquired.json'))
    else:
        assert not sys.argv[1:]
        print('Frozen',len(rs),len(rs)*WIDTH,sha(HERE/'ranges.json'))
if __name__=='__main__':
    run()
