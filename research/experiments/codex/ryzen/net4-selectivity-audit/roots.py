from audit import *
def data(j):
    import numpy as np
    with np.load(R/f'raw/{j:03}.npz') as a:
        p=a['p'];obs=a['obs'];link=a['link']
    tr=obs[:,10:].reshape(-1,4,20)
    why=np.where(tr[:,:,3]>0,tr[:,:,3],np.where(tr[:,:,10]>0,5,6))
    return p,link,tr,why
def choose(j):
    import numpy as np
    p,link,tr,why=data(j)
    hit=(tr[:,:,1]==1)
    flag=hit.any(1)
    a,b=np.where((~flag[:,None])&(tr[:,:,0]!=0))
    done=set()
    def spec(i,r):
        t=tr[i,r]
        return dict(i=int(i),rank=int(r),entry=int(p[i,0]),key=int(p[i,7]),ply=int(p[i,6]),d=int(p[i,1]),beta=int(p[i,8]),
            move=int(t[0]),reason=int(why[i,r]),n0=int(t[5]),red=int(t[10]),margin=int(t[15]),cost=int(t[18]))
    pairs=[]
    for i in np.flatnonzero(flag):
        r=np.flatnonzero(hit[i])[0]
        order=np.lexsort((b,a,abs(p[a,0]-p[i,0]),abs(p[a,6]-p[i,6]),abs(b-r),abs(p[a,1]-p[i,1]),why[a,b]!=why[i,r]))
        k=next((k for k in order if a[k] not in done),None)
        assert k is not None
        done.add(a[k])
        pairs.append(dict(target=spec(i,r),control=spec(a[k],b[k])))
    return pairs
def lane(i):
    pin(i);e,t=start('audit')
    import numpy as np,chess
    jobs=read(R/'assign.json')[i]
    for j in jobs:
        c=CASES[j];its=c['its'];limit=its[-1]['nodes']
        dest=R/f'root/{j:03}.json'
        if dest.exists():continue
        def play(v=None,fixed=False):
            prefix(e,c)
            cap=100000000 if fixed else limit
            e.sinfo=np.pad(e.sinfo,(0,20));e.sinfo[12]=cap
            if v:e.sinfo[13:19]=[v[k] for k in ('entry','key','ply','d','beta','move')]
            m,s,d=e.search(c['fen'],120000,120000,max_depth=len(its) if fixed else 64,allow_rescue=False)
            verify_position(e)
            assert chess.Board(c['fen']).is_legal(chess.Move.from_uci(m))
            info=e.last_info
            got=[{q:r[q] for q in its[0]} for r in info['iterations']]
            nodes=int(e.sinfo[0])
            assert nodes==cap or (not e.sinfo[1] and (fixed or abs(s)>29000))
            if not v:
                assert got==its and m==its[-1]['move'] and s==its[-1]['score_cp'] and nodes==limit
            else:
                assert e.sinfo[19]==1 and e.sinfo[21]==v['n0']
                assert e.sinfo[20]==(v['reason'] if v['reason']<=4 else 0)
                if v['reason']>=5:assert e.sinfo[22]==v['red']
                if e.sinfo[25]:
                    assert e.sinfo[23]==v['margin'] and e.sinfo[24]==v['cost'],(j,v,e.sinfo[19:28])
                first=next(t for t,r in enumerate(its) if r['nodes']>=v['entry'])
                assert got[:first]==its[:first]
            return dict(m=m,s=s,d=d,n=nodes,partial=info['partial_iteration_used'],its=got,trace=e.sinfo[19:28].tolist())
        ref=play()
        pairs=choose(j)
        for pair in pairs:
            for label in ['target','control']:
                a=pair[label]
                a['run']=play(a)
                if a['run']['m']!=ref['m']:
                    a['sameDepth']=play(a,True)
        save(dest,dict(j=j,ref=ref,pairs=pairs,cpu=CPUS[i]))
        print(j,len(pairs),flush=True)
if __name__=='__main__':
    if len(sys.argv)==2:lane(int(sys.argv[1]))
    else:
        if not (R/'assign.json').exists():
            jobs=[[] for _ in range(6)];weights=[0]*6
            cases=[]
            for j,c in enumerate(CASES):
                if c['test']:cases.append(((2*len(choose(j))+1)*c['its'][-1]['nodes'],j))
            for w,j in sorted(cases,reverse=True):
                i=weights.index(min(weights));weights[i]+=w;jobs[i].append(j)
            save(R/'assign.json',jobs)
            print(weights,flush=True)
        (R/'root').mkdir(exist_ok=True)
        run(__file__,'root')
