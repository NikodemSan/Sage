from window import *
jobs=[['g5'],['g0'],['g1'],['g7']]
def worker(i,keys):
    z=engine(read(P/'cases.json')[keys[0]]['case'].get('arm','pin'),i)
    for k in keys:
        a,exp=beginning(k,z)
        w=read(W/f'raw/windows-{k}.json')
        q=w['diff']['wide']; idx=q['prefix']; par=q['nextA']['parent']; se=par+1
        p=next(x for x in q['a'] if x['index']==par)
        edge=-p['tts']
        l,h,d=map(exp['6'].get,('lo','hi','actual'))
        arms={name:(w['results'][name]['low'],w['results'][name]['high']) for name in ('normal','wide','lower','upper')}
        arms.update({f'edge{j:+}':(edge+j,h) for j in (-1,0,1)})
        out={}
        def extract(r,t):
            return dict(**r,parent=info(t,par),exclude=info(t,se),child=info(t,idx),top=info(t,0))
        for name,(lo,hi) in arms.items():
            r,t=run(z,a,d,lo,hi,limit=24000)
            if name in w['results']:assert hashlib.sha256(t.tobytes()).hexdigest()==w['results'][name]['trace_hash']
            if name=='normal':ref=t
            b=extract(r,t);x=b['parent'];y=b['exclude'];c=b['child']
            if not np.array_equal(ref[:idx+1,[0,1,2,3,7,8,9,10,11,12]],t[:idx+1,[0,1,2,3,7,8,9,10,11,12]]):
                out[name]=dict(unmatched=True,baseline=b);continue
            assert (p['tts'],p['ttmove'],(-lo if par==0 else min(-lo,30001-p['ply'])),p['depth'],2)==(x['tts'],x['ttmove'],x['beta'],x['depth'],x['flag'])
            assert y['end']==idx and y['parent']==par and y['stage']==5 and y['result']>=y['beta']==x['tts']-2*x['depth']<x['beta']
            short=int(lo>=edge)
            assert c['depth']==p['depth']-1-short and c['move']==p['ttmove'] and c['red']==0
            new=c['depth']+2*short-1
            u,v=run(z,a,d,lo,hi,limit=24000,adjust=(idx,8,new,0))
            assert np.array_equal(t[:idx,:13],v[:idx,:13]) and np.array_equal(t[idx,[0,1,2,3,5,6,7,8,9,10,11,12]],v[idx,[0,1,2,3,5,6,7,8,9,10,11,12]]) and v[idx,4]==new
            out[name]=dict(baseline=b,reverse=extract(u,v))
            if name=='normal':restored=v
            if name=='wide':second=contrast(restored,t)
            print(k,name,lo,hi,c['depth'],r['score'],r['nodes'],'->',u['score'],u['nodes'],'child',c['result'],info(v,idx)['result'],flush=True)
        write(W/f'raw/causal-{k}.json',dict(case=k,plan=sha(W/'causal.json'),index=idx,edge=edge,arms=out,second=second))
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2:])
    else:
        write(W/'causal.json',dict(script=sha(Path(__file__)),jobs=jobs,design='At the first observed shortening, reverse just its depth decision in each of four windows plus edge -1, equal, +1, holding upper fixed. Require matching exclusion path. Compare with unadjusted controls and locate next divergence.'))
        batch(jobs,__file__)

