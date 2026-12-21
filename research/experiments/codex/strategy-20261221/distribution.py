"""Descriptive comparison. All public inputs are addressed via the frozen Git commit."""
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
import tarfile

import numpy as np

from inventory import HERE, PREFIX, PRIMARY, REF, git, table

A='product-20261219/net4-'
B='product-review-20261221/net4-'
MAT=dict(zip('PNBRQKpnbrqk',[100,320,330,500,900,0,-100,-320,-330,-500,-900,0]))
BANDS=['0-50','50-100','100-200','200-400','400+']
MATS=['0-50','51-150','151+']


def blob(path):
    return git('show',REF[PRIMARY]+':'+PREFIX+path)


def archive():
    out=defaultdict(lambda:np.zeros((33,5,3,2),np.int64))
    with (HERE/'training.tsv').open(encoding='utf-8') as f:
        for r in csv.DictReader(f,delimiter='\t'):
            pos=(int(r['pieces']),BANDS.index(r['abs_label_cp']),MATS.index(r['abs_material']),int(r['both_queens']))
            out[r['source']][pos]=sum(int(r[k]) for k in ['lost','drawn','won'])
    m=json.loads(blob('ryzen/scale812/data/manifest.json'))
    all_hist=sum(np.array(r['piece_counts']) for r in m['train'])
    assert np.array_equal(out['all'].sum((1,2,3)),all_hist)
    assert np.array_equal(out['validation'].sum((1,2,3)),m['validation']['piece_counts'])
    assert np.array_equal(out['all'],sum(z for key,z in out.items() if key.endswith('.binpack')))
    return out


def index(row):
    d=row['decision']
    board=d['fen'].split()[0]
    n=sum(p in MAT for p in board)
    assert d['pc']==n
    a=abs(sum(MAT.get(p,0) for p in board))
    return n,int(a>50)+int(a>150),int('q' in board and 'Q' in board)


def game_mix():
    raw=gzip.decompress(blob('decision-replay-20261220/net4-product-decisions/decisions.json.gz'))
    assert hashlib.sha256(raw).hexdigest()=='1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'
    data=json.loads(raw)
    assert len(data)==20648
    out=defaultdict(lambda:np.zeros((33,5,3,2),np.float64))
    for r in data:
        n,m,q=index(r)
        d=r['decision']
        for source,score in [('sf',r['nom_cp']),('sage',d['score_cp'])]:
            b=sum(abs(score)>x for x in (50,100,200,400))
            idx=n,b,m,q
            out[source+'-roots'][idx]+=1
            out[source+'-ms'][idx]+=d['elapsed_ms']
            out[source+'-nodes'][idx]+=d['nodes']
            out[source+'-flags'][idx]+=int(r['primary'])
            if not d['capture'] and not d['promotion'] and not d['in_check']:
                out[source+'-noncapture-ms'][idx]+=d['elapsed_ms']
    assert out['sf-flags'].sum()==100
    assert round(out['sf-ms'].sum(),3)==39116211.753
    return out


def internal():
    # These are selected conventional-512 quiet children, not a uniform sample of qsearch.
    root=A+'width512-depth-rows/'
    manifest=json.loads(blob(root+'collection-sha256.json'))
    roots={(t['group'],t['i']):sum(p in MAT for p in t['root']['fen'].split()[0])
           for t in json.loads(blob(root+'roots.json'))}
    out=defaultdict(list)
    seen=set()
    with tarfile.open(fileobj=io.BytesIO(blob(root+'rows.tar.gz'))) as t:
        for item in t:
            if not item.name.endswith('.npz'):continue
            name=item.name.split('/')[-1]
            g,j=name[0],int(name[1:4])
            assert (g,j) not in seen
            seen.add((g,j))
            data=t.extractfile(item).read()
            assert hashlib.sha256(data).hexdigest()==manifest['rows/'+name]
            with np.load(io.BytesIO(data),allow_pickle=False) as z:
                x=z['x']
            # Quiet move preserves count. Only use the observed raw evaluation.
            usable=x[x[:,21]==1]
            assert len(usable)>0 and np.all(usable[:,19]<=roots[g,j])
            h=np.zeros((33,5),np.float64)
            np.add.at(h,(usable[:,19],np.searchsorted([50,100,200,400],np.abs(usable[:,22]))),1)
            out[g].append(h)
            if 21<=roots[g,j]<=28:out[g+'-from21-28'].append(h)
    assert seen==set(roots)
    assert sum(x.sum() for x in out['A'])==71190 and sum(x.sum() for x in out['B'])==83048
    return out


def shares(h):
    t=h.sum()
    masks=(h[21:],h[21:29],h[:,:2],h[21:29,:2],h[21:29,:3],h[21:29,1:3],h[:9],h[:,3:])
    result=[round(100.0*float(x.sum())/t,3) for x in masks]
    if h.ndim>2:
        result.extend([round(100.0*float(x.sum())/t,3) for x in
                       (h[21:29,:2,0],h[21:29,:2,:,1],h[21:29,:2,0,1])])
    else:
        result.extend(['-']*3)
    return result


def main():
    h=archive()
    h.update(game_mix())
    rows=[]
    for tag,a in sorted(h.items()):
        rows.append((tag,round(float(a.sum()),3),*shares(a)))
    for group,items in sorted(internal().items()):
        h1=sum(items)
        rows.append(('512-'+group+'-nodes',int(h1.sum()),*shares(h1)))
        rows.append(('512-'+group+'-equal_roots',len(items),*shares(sum(a/a.sum() for a in items))))
    table('distribution.tsv',('origin','total','pct_21plus','pct_21to28','pct_abs100','pct_21to28_abs100',
                              'pct_21to28_abs200','pct_21to28_abs51to200','pct_8orless','pct_abs_over200',
                              'pct_21to28_abs100_mat50','pct_21to28_abs100_queens','pct_21to28_abs100_mat50_queens'),rows)


if __name__=='__main__':
    assert __debug__
    main()
