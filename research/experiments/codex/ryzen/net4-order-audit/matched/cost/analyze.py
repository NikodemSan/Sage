from base import *
import numpy as np
for f,h in read(R/'freeze.json').items():assert sha(R/f)==h
rows=[read(R/f'raw/{i:03}.json') for i in range(48)]
out={}
rng=np.random.default_rng(141227)
rep=rng.multinomial(48,np.ones(48)/48,10000)
parents=[np.array(read(R.parent/f'raw/{i:03}.json')['rows']).reshape(-1,14) for i in range(48)]
nodes=np.array([r['nodes'] for r in rows])
saved=np.array([(f[:,6]-f[:,9]).sum()*16 for f in parents])
out.update(pairedShare=saved.sum()/nodes.sum(),pairedShareCI=np.percentile((rep@saved)/(rep@nodes),[2.5,97.5]).tolist(),nodes=int(nodes.sum()),first=int(sum(r['counts'][0] for r in rows)))
for metric in ['tick','wall','cpu']:
    sums=np.array([[sum(a[metric] for a in r['rows'] if a['k']==k) for r in rows] for k in [0,1,8]])
    base=sums[0]
    out[metric]={}
    for k,v in zip([1,8],sums[1:]):
        rate=(v-base)/k
        diff=rep@rate/(rep@base)
        out[metric][k]=dict(rate=rate.sum()/base.sum(),ci=np.percentile(diff,[2.5,97.5]).tolist(),
          perFirst=rate.sum()/(2*out['first']),aboveProxyCI=np.percentile(diff-(rep@saved)/(rep@nodes),[2.5,97.5]).tolist(),
          median=np.median(rate/base),positive=int((rate>0).sum()))
    out[metric]['basePerNode']=base.sum()/(2*nodes.sum())
print(json.dumps(out))
save(R/'summary.json',out)
