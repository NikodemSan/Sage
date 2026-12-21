"""Cross-tabulate the actual Product training cache. Run with Python 3.14.
The cache is a local derivative, not distributed. Its construction and pinned
source files are recorded in the previous rebuild, scale and Product reports.
"""
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import sys

import numba
import numpy as np

from inventory import table

VALUES=np.array([100,320,330,500,900,0,-100,-320,-330,-500,-900,0,0],dtype=np.int64)
SHAPE=(33,5,3,2,3)
BANDS=['0-50','50-100','100-200','200-400','400+']
MATS=['0-50','51-150','151+']


@numba.njit(nogil=True,cache=False)
def count(x):
    result=np.zeros(SHAPE,np.int64)
    for i in range(len(x)):
        n=mat=qw=qb=0
        for j in range(32):
            p=x[i,j]>>6
            if p==12:
                break
            mat+=VALUES[p]
            n+=1
            qw += p==4
            qb += p==10
        a=abs(mat)
        m=int(a>50)+int(a>150)
        # Integer arithmetic, multiply cp by 25. A raw unit = 8/25 cp under Product.
        c=8*abs(int(x[i,32]))
        b=int(c>1250)+int(c>2500)+int(c>5000)+int(c>10000)
        result[n,b,m,int(qw>0 and qb>0),1+(x[i,35]>>8)]+=1
    return result


def buf(p,digest):
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==digest
    return b


def verify(h,rec):
    assert int(h.sum())==rec['count']
    assert list(map(int,h.sum((1,2,3,4))))==rec['piece_counts']
    assert list(map(int,h.sum((0,1,2,3))))==rec['result_ldw']


def tables(root):
    path=root/'net4-scale812'
    manifest=json.loads(buf(path/'data/manifest.json','da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'))
    packed=json.loads(buf(path/'fast/blocks.json','5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d'))
    assert len(packed)==len(manifest['train'])==288
    v=manifest['validation']
    z=np.frombuffer(buf(path/'data'/v['file'],v['sha256']),'<i2').reshape(-1,40)
    val=count(np.ascontiguousarray(z[:,4:]))
    verify(val,v)
    assert val.sum()==262144
    def task(rec):
        block=packed[rec['file']]
        assert block['source']==rec['sha256']
        payload=buf(path/'fast/blocks'/block['file'],block['zip'])
        assert len(payload)==block['length']
        raw=zstd.decompress(payload)
        assert len(raw)==block['size'] and hashlib.sha256(raw).hexdigest()==block['plain']
        h=count(np.frombuffer(raw,dtype='<i2').reshape(-1,36))
        verify(h,rec)
        return h,rec['input']['source']
    summary={}
    with ThreadPoolExecutor(2) as pool:
        for h,key in pool.map(task,sorted(manifest['train'],key=lambda v:v['file'])):
            summary.setdefault(key,np.zeros(SHAPE,np.int64))
            summary[key]+=h
    assert len(summary)==3 and all(h.sum()==270532608 for h in summary.values())
    summary['all']=sum(summary.values())
    summary['validation']=val
    return summary


def emit(summary):
    rows=[]
    for key,h in sorted(summary.items()):
        for n in range(5,33):
            for b,m,q in np.ndindex((5,3,2)):
                v=h[n,b,m,q]
                if v.sum():
                    rows.append((key,n,BANDS[b],MATS[m],q,*map(int,v)))
    table('training.tsv',('source','pieces','abs_label_cp','abs_material','both_queens','lost','drawn','won'),rows)


if __name__=='__main__':
    assert __debug__
    hist=tables(Path(sys.argv[1]))
    emit(hist)
    print('All records', {k:int(h.sum()) for k,h in hist.items()})
