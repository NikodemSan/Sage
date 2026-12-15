from predict import *
def analyze_signal():
    selected={}
    assert risk(selected)==read(R/'risk.json')
    rows=read(R/'decisions.json')
    def metrics(v):
        positives=[r for r in v if r['delta22']>0]
        negatives=[r for r in v if r['delta22']<0]
        return dict(n=len(v),durable=sum(r['durable'] for r in v),changed=sum(r['changed'] for r in v),
              up=len(positives),down=len(negatives),positionsUp=sorted(set(r['j'] for r in positives)),positionsDown=sorted(set(r['j'] for r in negatives)),
              sum20=sum(r['delta20'] for r in v),sum22=sum(r['delta22'] for r in v))
    result={}
    for group in ('target','control'):
        v=[r for r in rows if r['group']==group]
        sub={'all':v,'laterOnly':[r for r in v if r['changed'] and not r['immediate']],
             'd12':[r for r in v if r['d']<=2],'d35':[r for r in v if r['d']>=3],
             'countDurable':[r for r in v if r['reason']=='count' and r['durable']],
             'countDurableSameDepth':[r for r in v if r['reason']=='count' and r['durable'] and r['retained']]}
        for k,s in selected.items():
            sub[k]=[r for r in v if (r['j'],r['entry'],r['rank']) in s]
            sub[k+'Count']=[r for r in sub[k] if r['reason']=='count']
        result[group]={k:metrics(a) for k,a in sub.items()}
    return result
if __name__=='__main__':
    result=analyze_signal()
    save(R/'signal.json',result)
    for k,v in result['target'].items():print(k,v)
