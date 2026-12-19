from study import *
import numpy as np
def main():
    screen=read(R/'screen.json')
    high=read(R/'deep.json')
    for cap,q in [(800000,screen),(4000000,high)]:
        assert json.loads(json.dumps(collect(cap)))==q
    rng=np.random.default_rng(17122617)
    report={}
    for k in 'BC':
        def describe(group):
            if not group:return {}
            d=np.array([r['loss'][k] for r in group])
            w=rng.multinomial(len(d),np.ones(len(d))/len(d),size=10000)
            ci=np.percentile(w@d/len(d),[2.5,97.5],axis=0)
            return dict(n=len(d),cp=float(d[:,0].mean()),ev=float(d[:,1].mean()),ci=ci.T.tolist(),pos=int((d[:,0]>0).sum()),neg=int((d[:,0]<0).sum()),
                screen=sum(large(a['loss'][k]) for a in group),cp_sum=int(d[:,0].sum()),ev_sum=float(d[:,1].sum()))
        out={tag:describe([a for a in screen if fn(a)]) for tag,fn in [('all',lambda a:True),('shared',lambda a:a['agree']),('distinct',lambda a:not a['agree'])]}
        out['groups']={}
        for l,h in [(7,11),(12,15),(16,21),(22,32)]:out['groups'][f'{l}-{h}']=describe([a for a in screen if l<=a['pieces']<=h])
        stable=[]
        for a in high:
            if not (large(a['loss'][k]) and large(a['screen'][k])):continue
            targets=[j+1 for j,u in enumerate(a['leaders'][k]) if u==a['m']['R']]
            stable.append(dict(i=a['i'],shared=a['agree'],pieces=a['pieces'],move=a['m'][k],ref=a['m']['R'],led=targets,d=len(a['leaders'][k]),
                screen=a['screen'][k],deep=a['loss'][k],score=a['prior'][a['m'][k]]['cp'],alt=a['prior'][a['m']['R']]['cp']))
        out['stable']=sorted(stable,key=lambda a:-a['deep'][1])
        out['control_deep_only']=sum(a['control'] and large(a['loss'][k]) for a in high)
        report[k]=out
        print(k,'stable',len(stable),'shared',sum(a['shared'] for a in stable),'led',sum(bool(a['led']) for a in stable),'controls',out['control_deep_only'])
        for name in ['all','shared','distinct']:print(name,out[name])
    dump('summary.json',report)
    dump('sha256.json',{p.name:sha(p) for p in R.glob('*.*') if p.is_file() and p.name!='sha256.json'})
if __name__=='__main__':main()

