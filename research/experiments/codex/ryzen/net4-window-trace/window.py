"""Measure child directly in the perspective of the move being challenged."""
from instrument import *
import numpy as np
def beginning(k,z):
    import zboard as zb
    meta=read(W/f'raw/capture-{k}.json')
    path=W/f'state/{k}.npz'
    assert meta['state']==sha(path)
    with np.load(path,allow_pickle=False) as f:
        a=[f[str(i)] for i in range(len(f.files))]
    a=[v.item() if not v.shape else v for v in a]
    direct=k.startswith('t10')
    v=read(P/f'raw/{"detail" if direct else "child"}-{k}.json')
    j=v['index'] if direct else v['hits'][0]
    exp={m:(v['arms'][m]['first'] if direct else v['arms'][m]['rows'][j]) for m in ('0','3','6')}
    target=exp['6']
    s=a[9];s[65:]=0;s[69]=int(not direct);s[73]=1;s[66]=j+1;s[67]=6;s[12]=0
    a[10][0]=time.perf_counter()+120
    z.negamax(*a)
    assert s[74]==1 and s[65]==j and s[0]==target['before']
    assert a[1][zb.ST_PLY]==(1 if direct else 2)
    assert zb.move_to_uci(int(s[128+32*j]))==target['move']
    prior=read(P/f'raw/{k}.json')['trace'][-1]['stages'] if direct else v['check']['rows']
    assert parse(s)==prior[:j]
    s[65:]=0;s[69]=1
    a[27]=True
    return a,exp
def run(z,a,d,low,high,cut=False,limit=20000,adjust=None):
    v=[x.copy() if isinstance(x,np.ndarray) and (i<=19 or i==23) else x for i,x in enumerate(a)]
    v[6:9]=[d,-high,-low];v[28]=bool(cut)
    s=np.zeros(25000+len(columns)*limit,dtype=np.int64);s[:65]=v[9][:65];s[69]=1;s[78]=limit;s[80]=-1
    if adjust is not None:
        idx,act,lo,hi=adjust
        s[81:85]=[idx+1,lo,hi,act]
    v[9]=s;v[10][0]=time.perf_counter()+120
    score=-int(z.negamax(*v))
    assert not s[1] and s[90]==int(adjust is not None)
    t=s[25000:].reshape(-1,len(columns))[:s[79]]
    assert t[0,14]==-score and t[0,22]==s[79]
    return dict(score=score,nodes=int(s[0]-a[9][0]),moves=int(s[79]),d=d,low=low,high=high,cut=bool(cut)),t
def info(t,i):
    import zboard as zb
    x=dict(zip(columns,map(int,t[i])))
    for n in ('move','ttmove','best'):
        x[n]=zb.move_to_uci(x[n]) if x[n] else None
    x['reason']=reasons[x['reason']]
    return x
def contrast(t,u):
    n=min(len(t),len(u))
    mismatch=np.any(t[:n,[0,1,2,3,4,7,8,9,10,11]]!=u[:n,[0,1,2,3,4,7,8,9,10,11]],axis=1)
    ix=int(np.argmax(mismatch)) if np.any(mismatch) else n
    def path(x,j):
        line=[]
        while j>=0:
            line.append(dict(index=j,**info(x,j)))
            j=int(x[j,0])
        return line[::-1]
    last=ix-1
    return dict(prefix=ix,a=path(t,last),b=path(u,last),nextA=info(t,ix) if ix<len(t) else None,nextB=info(u,ix) if ix<len(u) else None)
def worker(i,keys):
    cases=read(P/'cases.json')
    z=engine(cases[keys[0]]['case'].get('arm','pin'),i)
    plan=read(W/'plan.json')
    assert all(sha(W/k)==v for k,v in plan['scripts'].items())
    for k in keys:
        a,exp=beginning(k,z)
        l,h,d=map(exp['6'].get,('lo','hi','actual'))
        names={'ordinary':tuple(exp['0'][k] for k in ['actual','lo','hi','cut']),'normal':(d,l,h,False),'upper':(d,l,32000,False),'lower':(d,-32000,h,False),'wide':(d,-32000,32000,False)}
        results={};traces={}
        for name,vals in names.items():
            r,t=run(z,a,*vals,limit=24000)
            if name in ['ordinary','normal','wide']:
                ref=exp[{'ordinary':'0','normal':'6','wide':'3'}[name]]
                assert (r['score'],r['nodes'])==(ref['score'],ref['after']-ref['before']),(k,name,r,ref)
            results[name]=dict(**r,top=info(t,0),trace_hash=hashlib.sha256(t.tobytes()).hexdigest())
            traces[name]=t.copy()
        diff={key:contrast(traces['normal'],traces[key]) for key in ['upper','lower','wide']}
        write(W/f'raw/windows-{k}.json',dict(case=k,plan=sha(W/'plan.json'),before=exp['6'],results=results,diff=diff))
        print(k,l,h,[(n,r['score'],r['nodes'],r['top']['best']) for n,r in results.items()],flush=True)
        del a
def batch(jobs,src):
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda v:subprocess.run([sys.executable,'-B',src,str(v[0]),*v[1]],check=True),enumerate(jobs)))
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2:])
    else:
        write(W/'plan.json',dict(scripts={n:sha(W/n) for n in ['capture.py','capture.json','instrument.py','build.json','window.py']},
            design='Pause immediately before the selected recursion. Validate ordinary, full-depth available window and full range with previous scores and nodes. Hold nominal child depth and PV role fixed and widen only the lower edge, upper edge or both in nominated mover coordinates. Record first differing call and preceding path.'))
        batch(lanes,__file__)
