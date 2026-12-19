"""Grade every pair. Positive gains mean using the archived first move would help."""
import numpy as np,chess
from quality import OUT,lock
from prefix import R,read,sha,save

def load():
    assert read(OUT/'lock.json')==lock()
    for k,h in read(OUT/'ok.json').items():assert sha((OUT/k).read_bytes())==h
    arr=[]
    for t in read(R/'probes.json'):
        i=t['i']
        rec=read(OUT/f'{i:04d}.json')
        assert t==rec['input'] and i%6==rec['lane']
        vals=[]
        for r,(fen,teacher,m,n) in zip(rec['result'],t['child'],strict=True):
            p=chess.Board(t['fen'])
            p.push_uci(m)
            assert p.fen()==fen and p.parse_uci(n) and p.turn!=t['white']
            b=r['sage']
            assert b['stats']['stop']==0 and p.parse_uci(b['ret'][0]) and b['stats']['nodes']>0
            for k,count in [('lo',120000),('hi',500000)]:
                q=r[k]
                assert q['nodes']>=count or q['mate'] is not None
                z=p.copy(stack=False)
                for u in q['pv']:z.push_uci(u)
            vals.append([teacher,b['stm'],b['ret'][1],r['lo']['cp'],r['hi']['cp']])
        diff=np.subtract(vals[1],vals[0]).tolist()
        assert 10<=diff[0]<=180
        arr.append([i,t['frame'],t['white'],t['pieces'],*diff])
    assert len(arr)==1536
    return np.array(arr)
def derive(arr,ref):
    # Direction first vs second. Positive reference gap favors first. Negative model gap selects second.
    gap=np.clip(arr[:,ref],-300,300)
    info=dict(reference_gap=gap,agree=(np.sign(gap)+1)*.5,archive_regret=(-gap).clip(0),unstable=arr[:,7]*arr[:,8]<0)
    for k,j in [('static',5),('d10',6)]:
        p=(1-np.sign(arr[:,j]))*.5
        reg=p*gap.clip(0)+(1-p)*(-gap).clip(0)
        info[k+'_second']=p
        info[k+'_second_exclusive']=arr[:,j]<0
        info[k+'_tie']=arr[:,j]==0
        info[k+'_gain']=p*gap
        info[k+'_regret']=reg
        assert np.allclose(reg-info['archive_regret'],info[k+'_gain'])
    return info
def aggregate(arr,ref):
    stats=derive(arr,ref)
    a={}
    for key,mask in {'all':arr[:,0]>=0,'crowded':arr[:,3]>=21,'lighter':arr[:,3]<21,'white':arr[:,2]==1,'black':arr[:,2]==0}.items():
        means={k:float(np.mean(v[mask])) for k,v in stats.items()}
        for k in ('static','d10'):
            use=mask & stats[k+'_second_exclusive']
            means[k+'_gain_when_reversed']=float(stats['reference_gap'][use].mean()) if use.any() else None
            means[k+'_archive_accuracy_reversed']=float(stats['agree'][use].mean()) if use.any() else None
        a[key]=dict(n=int(mask.sum()),**means)
    draw=np.random.default_rng(181232).integers(16,size=(20000,16))
    assert np.array_equal(arr[:,1],np.repeat(np.arange(16),96))
    a['intervals']={k:np.percentile(v.reshape(16,96).mean(1)[draw].mean(1),[2.5,97.5]).tolist() for k,v in stats.items()}
    return a
def main():
    arr=load()
    low=aggregate(arr,7)
    hi=aggregate(arr,8)
    gate=dict(teacher=hi['all']['agree']>=.7,advantage=hi['all']['static_gain']>=4,
              uncertainty=hi['intervals']['static_gain'][0]>1,colors=min(hi[x]['static_gain'] for x in ('white','black'))>0,
              shallow=low['all']['static_gain']>0,crowded=hi['crowded']['static_gain']>0,search=hi['all']['d10_gain']>0)
    save(OUT/'result.json',dict(archive=sha((OUT/'ok.json').read_bytes()),lo=low,hi=hi,gate=gate,passed=all(gate.values())))
    print(hi['all'],hi['intervals']['static_gain'],hi['intervals']['d10_gain'],gate)
if __name__=='__main__':main()
