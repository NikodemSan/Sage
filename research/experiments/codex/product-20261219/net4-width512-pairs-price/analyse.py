from prepare import R,sha,arms,json
import numpy as np
p=json.loads((R/'plan.json').read_bytes())
for f,h in p['hashes'].items():assert sha(R/f)==h
ref,*rows=map(json.loads,(R/'counter8-verified.jsonl').read_text().splitlines())
data=list(map(json.loads,(R/'timed.jsonl').read_text().splitlines()))
assert len(data)==6+6*48*6
for x in data[:6]:assert x['checks']==ref['checks'] and x['digest']==ref['digest']
ns=np.zeros((6,6,48),np.int64)
count=np.zeros((6,48,3),np.int64)
for row in data[6:]:
    i=arms.index(row['arm'])
    pos=row['req']['i']
    j=row['req']['rep']
    assert row['result']==rows[pos]['result']
    assert row['req']['cpu']==(i+j)%6*2 and ns[i,j,pos]==0
    ns[i,j,pos]=row['ns']
    if row['arm']=='trace':count[j,pos]=row['counters']
assert ns.min()>0 and np.all(count==count[0])
w=np.random.default_rng(181218).multinomial(48,np.ones(48)/48,20000)
probe,miss,features=count[0].sum(0).tolist()
nodes=sum(x['result']['nodes'] for x in rows)
s=ns.sum(1)
assert probe>=miss>0 and features>0
report=dict(verified=len(data)-6,input=sha(R/'plan.json'),timings=sha(R/'timed.jsonl'),nodesPerArm=nodes*6,
            probes=probe,miss=miss,features=features,hitRate=1-miss/probe,missPerNode=miss/nodes,avgEdges=features/miss)
for j,a in enumerate(arms):
    ci=np.quantile(100*((w@s[0])/(w@s[j])-1),[.025,.975])
    report[a]=dict(nps=round(nodes*6e9/s[j].sum()),nsPerNode=float(s[j].sum()/(6*nodes)),speedPercent=100*(s[0].sum()/s[j].sum()-1),ci=ci.tolist())
with (R/'summary.json').open('x') as f:json.dump(report,f,indent=1)
print(report)
