"""Score both final exports through the unchanged playing evaluator and an integer oracle."""
from config import *
import csv
import io
import runpy
import numpy as np

PINS={
 'zboard.py':'ff52f3d09f74cad08c609f5f0abb7a5abec1d1aef21b28a053c0be8b9a04b85f',
 'zeval.py':'59f7232437bc20324edab8d663e38e6c66bfd6a061e0fd9ce94a0969fc8c8e1c',
 'oracle.py':'5d717af7831ecb39d975ef9ddb2aa5306881d0a452263077f46b178219218f75',
 'deltas.py':'f8342ee3a4b6812a7e94cb91b95a4ab5db294442f885caad787ac6dbdbc31896',
 'test.json':'bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9',
 'fast/run-4/verified.json':'283e5fecc342e3b465b7de7ab5ca7f031bcfb5d19b3670d65acfb6655e06e242',
}


def panel():
    test=read(MODEL/'test.json')
    assert len(test)==837
    out=[dict(source='legacy',frame=-1,index=i,fen=x['fen'],judge=x['cp']) for i,x in enumerate(test)]
    positions=read(A/'private/panel.json')
    with (A/'scores.csv').open() as f:
        scores=list(csv.DictReader(f))
    for x,y in zip(positions,scores,strict=True):
        assert (x['arm'],x['i'],x['index'])==(y['arm'],int(y['i']),int(y['index']))
        if x['i']%2==1:
            out.append(dict(source=x['arm'],frame=x['i'],index=x['index'],fen=x['fen'],
                            judge=int(y['judge']),ref=int(y['product'])))
    return out


def active(path,rows,z,zb,ze):
    assert np.array_equal(ze.KING_REGION,ze.king_region_table(str(path)))
    assert np.array_equal(ze.MG,z['mg']) and np.array_equal(ze.EG,z['eg'])
    assert np.array_equal(z['w1'][-1],z['b1'])
    bd,st,undo,hs=zb.new_state()
    acc=np.zeros((zb.MAX_PLY+2,2,1040),np.int32)
    w2=np.ascontiguousarray(z['w2'],np.float64)
    b2=np.int32(z['b2'])
    for x in rows:
        zb.set_fen(bd,st,x['fen'])
        st[zb.ST_PLY]=0
        ze.nn_refresh(bd,acc,0,z['w1'],z['b1'])
        yield int(ze.evaluate(bd,st,1,ze.TBL_MG,ze.TBL_EG,acc,0,z['w1'],w2,b2))


def incremental(arm,path,weight):
    p=R/f'{arm}-incremental.json'
    temp=AREA/f'{arm}-inc.json'
    argv=sys.argv
    try:
        sys.argv=[str(MODEL/'deltas.py'),str(path),str(temp)]
        runpy.run_path(sys.argv[0],run_name='__main__')
    finally:
        sys.argv=argv
    v=read(temp)
    assert v['weights']==weight and v['direct']['queries']==25541
    put(p,v)
    return sha(p)


def main():
    check_inputs()
    for n,h in PINS.items():
        checked(MODEL/n,h)
    end=read(R/'completed.json')
    assert end['lock']==sha(R/'recipe.json')
    sys.path.insert(0,str(MODEL))
    import zboard as zb
    import zeval as ze
    assert Path(zb.__file__)==MODEL/'zboard.py' and Path(ze.__file__)==MODEL/'zeval.py'
    from panel import quality
    q=quality()
    rows=panel()
    enc=np.array([q.encode(x['fen']) for x in rows],np.int16)
    for row,count in zip(rows,np.count_nonzero(enc[:,:32]!=768,axis=1),strict=True):
        row['pieces']=int(count)
    old=read(RUN/'verified.json')['scores']['product1024']
    report={}
    for arm in ('parent',)+ARMS:
        if arm=='parent':
            path=checked(RUN/'epoch-4.npz',WEIGHTS)
        else:
            path=checked(R/f'{arm}.npz',end['arms'][arm]['export']['sha256'])
        z=dict(np.load(path,allow_pickle=False))
        played=np.array(list(active(path,rows,z,zb,ze)),dtype=np.int64)
        w=z['w1']
        v=z['w2'].reshape(8,-1).astype(np.int64)
        ref=q.compute(enc,w,v,z['mg'],z['eg'],np.array([0,1,1,2,4,0]*2),
                      np.array([100,320,330,500,900,0]*2),1)
        assert np.array_equal(played,ref)
        if arm=='parent':
            assert np.array_equal(played[:837],old['per_row'])
            assert all(x['ref']==y for x,y in zip(rows[837:],played[837:],strict=True))
        for row,s in zip(rows,played,strict=True):
            row[arm]=int(s)
        report[arm]=dict(sha256=sha(path),exact=len(rows))
        if arm!='parent':
            report[arm]['incremental']=incremental(arm,path,sha(path))
    buf=io.StringIO(newline='')
    keys=['source','frame','index','pieces','judge','parent',*ARMS]
    writer=csv.DictWriter(buf,fieldnames=keys,extrasaction='ignore',lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    dst=R/'predictions.csv'
    if dst.exists():
        assert dst.read_bytes()==buf.getvalue().encode()
    else:
        dst.write_bytes(buf.getvalue().encode())
    put(R/'evaluation.json',dict(engines=report,code=sha(R/'evaluate.py'),pins=PINS,
                                predictions=sha(dst),completed=sha(R/'completed.json')))
    print('Exact integer parity',len(rows),len(report))


if __name__=='__main__':
    main()
