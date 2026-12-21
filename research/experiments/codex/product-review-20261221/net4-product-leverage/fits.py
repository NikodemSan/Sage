"""Compare the two existing same-cost fits on the corrected historical panels."""
import information as source
from information import q, np, R, D, read, sha, emit, inputs
def main():
    assert __debug__ and sha(R/'information.py')=='b12d7f67c280ea7e5843a76a2b816ae664703f2a0081aeb2db043265575b2fd8'
    wire=D/'net4-product-transfer/scores.npz'
    assert sha(wire)=='af315838991aa92cedffd060d022f41b9fca6133ee705b5c65e88eac434a2855'
    raw=np.load(wire);z={k:raw[k] for k in raw.files}
    assert sha(R/'frozen.npz')==read(R/'information.json')['arrays']
    prev=np.load(R/'frozen.npz')
    meta=prev['meta']
    records,_=inputs()
    protected=D/'net4-width512/test.json'
    assert sha(protected)=='bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9'
    test=np.array([q.encode(x['fen']) for x in read(protected)],np.int16)
    roots=np.array([q.encode(records[i]['decision']['fen']) for i in meta[:,0]],np.int16)
    origin=z['rows'].reshape(-1,36)
    replies=z['reply'].reshape(-1,36)
    leaf=z['leaf'].reshape(-1,36)
    whole=np.ascontiguousarray(np.concatenate([test,roots,origin,replies,leaf]))
    baseline=np.concatenate([prev['parents'][:,0],prev['first'][:,:,0].reshape(-1),prev['reply'][:,:,0].reshape(-1),z['leaf_parent'].reshape(-1)])
    parts=[baseline];ids={}
    for tag,name,checksum in [('Relative','net4-sibling-train','98d5507b8c891df641ca4162a2e1c5bb566e192a39a921ae01c630121432069e'),
                              ('Absolute','net4-product-value','b8fdf06e8d96ab1524cdd36e807c50ec520ab949e5a458003699c0d64db3f24d')]:
        path=D/name/'run'
        assert sha(path/'result.json')==checksum
        h=read(path/'result.json')['checksums']
        for k in ['candidate.npz','comparison.npz']:assert sha(path/k)==h[k]
        ids[tag]=h['candidate.npz']
        model=dict(np.load(path/'candidate.npz',allow_pickle=False))
        y=q.compute(whole,model['w1'],model['w2'].reshape(8,-1).astype(np.int64),model['mg'],model['eg'],
                    np.array([0,1,1,2,4,0]*2),np.array([100,320,330,500,900,0]*2),1)
        assert np.array_equal(y[:837],np.load(path/'comparison.npz')['trial_test'])
        parts.append(y[837:])
    source.LABELS=['P','Relative','Absolute']
    values=np.stack(parts,axis=1)
    t,f,b,l=np.split(values,np.cumsum([len(roots),len(origin),len(replies)]))
    a,c=source.results(z,meta,t.astype(float),f.reshape(-1,2,3).astype(float),b.reshape(-1,2,3).astype(float))
    for pack,field in [(a,'roots'),(c,'choices')]:
        prior=read(R/'information.json')[field]
        for k,v in pack.items():assert v['models']['P']==prior[k]['models']['P']
    frontier=D/'net4-product-opportunity/frontier.json'
    assert sha(frontier)=='ee2fbf513f2596aa8e0126b9d604fdb64161d99bc0199d176552da907c5dad5b'
    j=read(frontier)
    for k in ('sf120','sf30'):
        gt=np.array(j[k],float)
        good=np.max(abs(gt),axis=1)<=300
        spread=gt[:,1]-gt[:,0]
        gap=l[1::2].astype(float)-l[::2]
        cost=(.5-.5*np.sign(gap*spread[:,None]))*abs(spread[:,None])
        c[k+'_uncapped']=source.stats(cost,np.array(j['group']),good)
        c[k]=source.stats(np.minimum(300,abs(spread[:,None]))*(.5-.5*np.sign(gap*spread[:,None])),np.array(j['group']),good)
    assert c['sf120']['n']==577 and abs(c['sf120']['models']['P']['cost']-14.6768)<.0001
    assert abs(c['sf120_uncapped']['models']['P']['cost']-15.090987868284229)<1e-12
    p=R/'fits.npz'
    if p.exists():assert np.array_equal(np.load(p)['values'],values)
    else:
        with p.open('xb') as handle:np.savez_compressed(handle,values=values)
    emit('fits.json',dict(arms=source.LABELS,networks=ids,arrays=sha(p),roots=a,choices=c))
    for k,v in list(a.items())+list(c.items()):
        print(k,v['n'],[(round(v['models'][name]['gain'],3),np.round(v['models'][name]['ci'],3).tolist()) for name in source.LABELS[1:]])
if __name__=='__main__':main()
