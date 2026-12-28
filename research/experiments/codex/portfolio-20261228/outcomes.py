"""Read fixed training blocks. Estimate outcome frequencies at each score and deployment head."""
import sys, json, hashlib
from compression import zstd
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import csv,io
def table(name,columns,rows):
    path=Path(__file__).resolve().parent/name
    buf=io.StringIO()
    w=csv.writer(buf,delimiter='\t',lineterminator='\n')
    w.writerow(columns)
    w.writerows(rows)
    if path.exists():
        assert path.read_bytes()==buf.getvalue().encode()
    else:
        path.open('xb').write(buf.getvalue().encode())
import numpy as np
def expit(r):
    return np.exp(-np.logaddexp(0.,-r))

def sha(p,d):
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==d
    return b

def sample(root):
    base=root/'net4-scale812'
    blockfile=sha(base/'fast/blocks.json','5256dccedf624f20adfc0dffb43d250416ab59d575b7d1b1f42b1dbe15a9a91d')
    manifest=json.loads(sha(base/'data/manifest.json','da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'))
    assert blockfile==(Path(sys.argv[1])/'research/experiments/codex/ryzen/scale812/fast/blocks.json').read_bytes()
    blocks=json.loads(blockfile)
    # Dispersed intact blocks, equal source quotas. Independent groups of ranges, not independent games.
    per=np.zeros((2,3,8,1601,3),dtype=np.int64)
    for s in range(3):
        for j,k in enumerate((3,22,41,60,79,94)):
            key=f'{s}-{k:02d}.bin'
            rec=next(r for r in manifest['train'] if r['file']==key)
            z=blocks[key]
            assert z['source']==rec['sha256']
            data=zstd.decompress(sha(base/'fast/blocks'/z['file'],z['zip']))
            assert len(data)==z['size'] and hashlib.sha256(data).hexdigest()==z['plain']
            x=np.frombuffer(data,'<i2').reshape(-1,36)
            n=(x[:,:32]!=768).sum(axis=1)
            bucket=np.minimum(7,(n-2)//4)
            assert np.array_equal(np.bincount(n,minlength=33),rec['piece_counts'])
            cp=np.minimum(1600,np.abs(x[:,32].astype('i4')))
            out=(x[:,35]>>8).astype('i4')
            assert np.array_equal(np.bincount(out+1),rec['result_ldw'])
            out=np.where(x[:,32]>=0,out,-out)
            ids=3*(1601*bucket+cp)+out+1
            per[int(j in (1,4)),s]+=np.bincount(ids,minlength=8*1601*3).reshape(8,1601,3)
    assert per.sum()==50724864
    return per

def fit(h):
    # Fold scores around 0. Use symmetric win/loss thresholds, by active head.
    x=np.arange(len(h))*.32
    z=np.r_[x,-x]
    w=np.r_[h[:,2],h[:,0]]
    n=np.tile(h.sum(axis=1),2)
    # Two-parameter logistic fit, convex in slope and intercept.
    u=z/100.
    a,b=1.,-1.
    for _ in range(64):
        p=expit(u*a+b)
        error=p*n-w
        weight=n*p*(1-p)
        g=np.array([np.sum(u*error),np.sum(error)])
        if np.max(np.abs(g))<1e-11*n.sum():break
        cross=np.sum(u*weight)
        hess=np.array([[np.sum(u*u*weight),cross],[cross,np.sum(weight)]])
        delta=np.linalg.solve(hess,g)
        a,b=np.array([a,b])-delta/max(1.,np.max(np.abs(delta))/2.)
    else:raise ArithmeticError('Unconverged')
    temp=100./a
    assert temp>0 and b<0
    return -temp*b,temp

def main():
    full=sample(Path(sys.argv[2]))
    train,hold=full.sum(1)
    rows=[]
    detail=[]
    shifts=[]
    x=np.arange(1601)*.32
    bounds=np.array([0,12.5,25,50,75,100,125,150,200,300,400,512.1])
    for j,h in enumerate(train):
        c,k=fit(h)
        c2,k2=fit(hold[j])
        p=expit((x-c)/k)
        l=expit((-x-c)/k)
        model=.5+.5*(p-l)
        old=.95*expit(x/400)
        n=hold[j].sum(axis=1)
        outcome=hold[j][:,2]+.5*hold[j][:,1]
        expected=outcome/np.maximum(1,n)
        pre=old+.05*expected
        def rms(m):
            return round(float(np.sqrt(np.average((m-expected)**2,weights=n))),6)
        rows.append((j,h.sum(),n.sum(),round(c,3),round(k,3),round(c2,3),round(k2,3),rms(pre),rms(model)))
        for lo,hi in zip(bounds,bounds[1:]):
            mask=(x>=lo)&(x<hi)
            count=n[mask].sum()
            if not count:continue
            def avg(z):
                return round(float(np.average(z[mask],weights=n[mask])),5)
            detail.append((j,lo,hi,count,avg(x),avg(expected),avg(pre),avg(model),
                           round(float(hold[j][mask,1].sum()/count),5)))
        for s in range(3):
            a,b=fit(full[0,s,j])
            shifts.append((j,s,round(a,3),round(b,3)))
    table('calibration.tsv','head fit check win50_cp temperature_cp check_win50 check_temperature K400_curve_rmse outcome_curve_rmse'.split(),rows)
    table('by-source.tsv',('head','source','win50_cp','temperature_cp'),shifts)
    table('outcomes.tsv','head min_inc max_exc n mean_abs_cp label_points old_target new_curve draw_fraction'.split(),detail)
    print(rows)

if __name__=='__main__':
    assert __debug__
    main()
