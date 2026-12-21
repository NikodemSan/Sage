"""Public aggregate cross-checks. With a training directory check the raw format too."""
import csv
from pathlib import Path
import sys
import numpy as np
from distribution import archive,blob
from inventory import HERE,REF,PRIMARY
import json


def read(name):
    with (HERE/(name+'.tsv')).open(encoding='utf-8') as f:
        return list(csv.DictReader(f,delimiter='\t'))


def check_cache(path):
    from cache_mix import buf,count
    from compression import zstd
    manifest=json.loads(blob('ryzen/scale812/fast/blocks.json'))
    for k in ('0-00.bin','1-47.bin','2-95.bin'):
        r=manifest[k]
        v=zstd.decompress(buf(path/'net4-scale812/fast/blocks'/r['file'],r['zip']))
        x=np.frombuffer(v,dtype='<i2').reshape(-1,36)[::37]
        pc=(x[:,:32]!=768).sum(1)
        b=np.searchsorted([50,100,200,400],abs(x[:,32])*.32)
        code=x[:,:32]//64
        mat=np.array([100,320,330,500,900,0,-100,-320,-330,-500,-900,0,0])[code].sum(1)
        m=np.searchsorted([50,150],abs(mat))
        q=np.any(code==4,axis=1)&np.any(code==10,axis=1)
        h=np.zeros((33,5,3,2,3),np.int64)
        np.add.at(h,(pc,b,m,q.astype(int),1+x[:,35]//256),1)
        assert np.array_equal(h,count(x))
        print(k,len(x),'passed')


def main():
    assert len(REF)==19 and REF[PRIMARY].startswith('4a8b1e1')
    arch=read('archives')
    assert sum(int(r['records']) for r in arch)==6811
    all_rows=read('matches')
    assert sum(int(r['games']) for r in all_rows)==5264
    for r in all_rows:
        n=int(r['games'])
        assert sum(int(r[k]) for k in ['W','D','L'])==n
        h=[int(r[k]) for k in ('pair0','pair0.5','pair1','pair1.5','pair2')]
        assert sum(h)*2==n and sum(i*j for i,j in enumerate(h))==2*int(r['W'])+int(r['D'])
    summary={r['trial']:r for r in all_rows}
    for k,v in {'product-fresh':(35,313,12),'product-repaired':(39,307,14),'product':(141,360,99),
                '512':(170,354,76),'cross':(122,342,136),'2048':(103,382,115)}.items():
        assert tuple(int(summary[k][f]) for f in ('W','D','L'))==v
    for r in read('fast'):
        for f in ('W','D','L'):
            assert int(r['fav_'+f])+int(r['behind_'+f])==int(summary[r['trial']][f])
    assert archive()['all'][21:29,:2].sum()==113085090
    archived=json.loads(blob('product-review-20261221/net4-product-review11/mix.json'))
    for r in read('static'):
        if r['net'] in archived['errors']['21-28']['mae']:
            assert abs(float(r['21-28_n225'])-archived['errors']['21-28']['mae'][r['net']])<=0.000501
    print('Aggregate cross-checks passed')
    if len(sys.argv)>1:check_cache(Path(sys.argv[1]))


if __name__=='__main__':
    assert __debug__
    main()
