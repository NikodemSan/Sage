from roots import *
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
names=['all','count','futility','history','SEE','LMR','unreduced']
def gather():
    game=[];pr=[];le=[];tr=[];w=[]
    for j,c in enumerate(CASES):
        record=read(R/f'raw/{j:03}.json')
        assert record['sha']==sha(R/f'raw/{j:03}.npz') and record['its']==c['its']
        p,l,t,why=data(j)
        game.extend([j]*len(p));pr.extend(p);le.extend(l);tr.extend(t);w.extend(why)
    return tuple(np.array(v) for v in [game,pr,le,tr,w])
def calc():
    g,p,l,t,w=gather()
    held=np.array([CASES[j]['test'] for j in g])
    valid=t[:,:,0]!=0
    before=t[:,:,1]==1
    now=(t[:,:,15]>=0)&valid
    durable=now&(t[:,:,16]>=0)&(t[:,:,17]>=0)
    assert not np.any(durable&(t[:,:,9]!=3))
    rank=np.arange(4)[None,:]
    first=before&(before.cumsum(1)==1)
    tests={}
    for key,s in [('dev',~held),('test',held)]:
        sel=s[:,None]&valid
        assert int(first[sel].sum())==[935,622][int(key=='test')]
        def loops(mask):return int((s&mask.any(1)).sum())
        part=dict(loops=int(s.sum()),moves=int(sel.sum()),priorLoops=loops(before),slotLoops=loops(now),durableLoops=loops(durable),
            originalRetained=loops(before&now),originalDurable=loops(before&durable),originalAnySlot=loops(before.any(1)[:,None]&now),
            addedLoops=loops(~before.any(1)[:,None]&now),addedDurable=loops(~before.any(1)[:,None]&durable),positions=int(len(set(g[(before&durable).any(1)&s]))))
        for subgroup,which in [('all',valid),('early',p[:,1,None]<=2),('mid',p[:,1,None]>=3),('noQuiet',l[:,7,None]==0)]:
            counts={}
            for z,name in enumerate(names):
                m=sel&which&((w==z) if z else True)
                f=m&first; q=m&before
                controls=m&~before&~now&(t[:,:,9]==3)
                counts[name]=[int(x.sum()) for x in (m,q,q&now,q&durable,f,f&now,f&now&(t[:,:,16]>=0),f&durable,m&now,m&durable,
                        controls,controls&(t[:,:,16]>=0)&(t[:,:,17]>=0),f&(t[:,:,13]==1)&(w==5))]
            part[subgroup]=counts
        tests[key]=part
    return tests
if __name__=='__main__':
    x=calc()
    save(R/'counts.json',x)
    for k,a in x.items():
        print(k,{j:b for j,b in a.items() if type(b)!=dict})
        for n,row in a['all'].items():print(n,row)
    for q in ['early','mid','noQuiet']:print(q,x['test'][q]['all'])
