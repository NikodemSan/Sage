"""Static transfer audit. Use only frozen predictions and existing game prices."""
from pathlib import Path
import sys, os, time, hashlib
R=Path(__file__).resolve().parent
D=R.parent; C=D/'net4-product-contacts'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
assert __debug__ and sha(C/'evidence-sha256.json')=='e79c0f93bec3cb1f922726a3e146b0880249f405a9ca56c6776f7226a4065d9a'
sys.path.insert(0,str(C))
import probe as p
from probe import hold,read,q,np,numba,chess
arms=['placement','counts']
def inputs():
    hold(R/'PLAN.md');hold(Path(__file__))
    for name,expected in read(hold(C/'evidence-sha256.json')).items():
        if name in ('fit.npz','probe.py','PLAN.md','verified.json','REPORT.md','result.json'):hold(C/name,expected)
    hold(p.Q/'quality.py')
    net=hold(D/'net4-product1024/fast/run-4/epoch-4.npz','b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2')
    tables=dict(np.load(C/'fit.npz'))
    lines=read(hold(D/'net4-product-decisions/decisions.json','1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'))
    assert len(lines)==20648 and sum(not x['agreement'] for x in lines)==8738 and sum('second' in x for x in lines)==683
    front=read(hold(D/'net4-product-opportunity/frontier.json','ee2fbf513f2596aa8e0126b9d604fdb64161d99bc0199d176552da907c5dad5b'))
    z=D/'net4-product-pv-quality'
    pv=dict(np.load(hold(z/'scores.npz','277389b1e27d3e7fee93ddcb9dac2d3baf93cf55dfa8d55997bb53b8a08e9bbb')))
    record=read(hold(z/'probe.json','e0ed9baea489e97ff930bc42bde7892051dfbc9032189db5d59f021bbfc7739f'))
    return net,tables,lines,front,pv,record

@numba.njit
def values(rows,ray,w):
    result=np.zeros(len(rows),np.float64)
    board=np.empty(64,np.int32)
    men=np.empty(32,np.int32)
    for i,r in enumerate(rows):
        board[:]=-1
        n=0;seen=0
        u=-1;v=-1
        for k in range(32):
            c=int(r[k])
            if c==768:break
            if r[35]:c=((c+384)%768)^56
            if c//64==5:u=c%64
            elif c//64==11:v=(c%64)^56
            board[c%64]=c;men[n]=c;n+=1
        assert u>=0 and v>=0 and n>=7
        a=769+768*((u//16)*2+(u%8)//4);b=769+6144+768*((v//16)*2+(v%8)//4)
        for k in range(n):
            c=men[k];t=((c+384)%768)^56
            result[i]+=w[1+c]+w[a+c]+w[b+t]
            if len(w)>13057:
                for d in range(8):
                    for h in range(7):
                        target=ray[c,d,h]
                        if target<0:break
                        enemy=board[target]
                        if enemy<0:continue
                        result[i]+=w[13057+12*(c//64)+enemy//64]
                        break
    return result

def collect(lines):
    indices=[];groups=[];both=[];extras=[];after=[];prices=[]
    ids={s:i for i,s in enumerate(sorted({r['opening'] for r in lines}))}
    for i,r in enumerate(lines):
        if r['agreement']:continue
        z=r['decision'];g=r['first']
        board=chess.Board(z['fen'])
        assert board.is_valid() and board.occupied.bit_count()==z['pc']
        quiet=not board.is_check()
        reply_ok=True;pair=[];reply=[];status=True
        for k,m in [('played',z['move']),('alt',r['alt'])]:
            b=board.copy(stack=False)
            x=b.parse_uci(m)
            quiet=quiet and not b.is_capture(x) and not x.promotion
            b.push(x)
            if b.is_check() or b.occupied.bit_count()<7:
                status=False;break
            pair.append(q.encode(b.fen()))
            v=g[k]['pv']
            assert v and v[0]==m
            if len(v)<2:reply_ok=False;continue
            y=b.parse_uci(v[1])
            reply_ok=reply_ok and not b.is_capture(y) and not y.promotion
            b.push(y)
            if not b.is_check() and b.occupied.bit_count()>=7:
                reply.append(q.encode(b.fen()))
        if not status:continue
        assert len(pair)==2
        def price(tag):
            t=r[tag]
            raw=np.array([t[j]['cp'] for j in ('played','alt')]).clip(-300,300)
            assert raw[1]-raw[0]==t['cp']
            return int(np.clip(t['cp'],-300,300))
        indices.append(i);groups.append(ids[r['opening']])
        both.append(pair)
        after.append(reply if len(reply)==2 else pair)
        prices.append([price('first'),price('second') if 'second' in r else 0])
        extras.append([z['pc'],int(quiet),int(reply_ok),int(len(reply)==2),int('second' in r)])
    return {k:np.array(v,np.int32 if k=='id' else np.int16) for k,v in
            [('id',indices),('groups',groups),('rows',both),('reply',after),('prices',prices),('tags',extras)]}

def score(net,tables,rows):
    data=np.ascontiguousarray(rows.reshape(-1,36))
    base=p.get_parent(net,data)
    mat,_=p.design(data,p.gap(base))
    out=dict(parent=base.reshape(-1,2))
    for name in arms:
        w=tables[name]
        add=values(data,p.rays,w)
        scaled=base*(1+w[0]/128.)+add
        assert np.max(abs(p.gap(scaled)-p.gap(base)-mat[:,:len(w)]@w))<1e-9
        out[name]=scaled.reshape(-1,2)
        out[name+'_add']=(base+add).reshape(-1,2)
    return out

def stats(out,target,group,valid,absolute=None):
    def gaps(y):return y[valid,1].astype(float)-y[valid,0]
    g=target[valid].astype(float).clip(-300,300)
    assert len(g)
    keys,ix=np.unique(group[valid],return_inverse=True)
    amount=len(keys)
    columns=list(out)
    gap=np.stack([gaps(v) for v in out.values()],axis=1)
    cost=(.5-.5*np.sign(gap*g[:,None]))*abs(g[:,None])
    gains=cost[:,[0]]-cost
    gains=np.column_stack([gains, cost[:,columns.index('placement')]-cost[:,columns.index('counts')]])
    assert len(g)==len(ix)
    bins=np.stack([np.bincount(ix,weights=v,minlength=amount) for v in gains.T],axis=1)
    counts=np.bincount(ix,minlength=amount)
    rng=np.random.default_rng(21122601)
    sim=[]
    for j in range(20):
        sample=rng.integers(amount,size=(1000,amount))
        sim.append(bins[sample].sum(1)/counts[sample].sum(1)[:,None])
    ci=np.quantile(np.concatenate(sim),[.025,.975],axis=0)
    d=dict(n=len(g),groups=amount)
    for idx,k in enumerate(columns+['counts_vs_placement']):
        win=gains[:,idx]
        t=dict(gain=float(win.mean()),ci=ci[:,idx].tolist(),better=int((win>0).sum()),worse=int((win<0).sum()))
        if idx<len(columns):
            t.update(cost=float(cost[:,idx].mean()),changed=int(np.sum(np.sign(gap[:,0])!=np.sign(gap[:,idx]))),
                    gap_mae=float(abs(g-gap[:,idx]).mean()),sd=float(gap[:,idx].std()))
            if absolute is not None:
                errors=out[k][valid]-absolute[valid]
                t.update(mae=float(abs(errors).mean()),bias=float(errors.mean()),p95=float(np.percentile(abs(errors),95)))
        d[k]=t
    return d
def gate(s):
    out={}
    for k in arms:
        a=s['primary'][k]
        tests={'size':a['gain']>=.25,'interval':a['ci'][0]>-.25,'all':s['eligible'][k]['gain']>0,
          'price':k=='placement' or s['primary']['counts_vs_placement']['gain']>=.25}
        extra={'leaf':s['leaf120'][k]['gain']>0,'pv':s['pv500'][k]['gain']>0,
           'mae':s['pv500'][k+'_add']['mae']<=1.01*s['pv500']['parent']['mae']}
        out[k]=dict(rank=all(tests.values()),eval=all(tests.values()) and all(extra.values()),tests=tests,extra=extra)
    return out
def run():
    start=time.process_time()
    net,tables,lines,front,pv,record=inputs()
    z=collect(lines);idx=z['id']
    pc,quiet,reply,ok,deep=z['tags'].T
    primary=(quiet*reply).astype(bool)
    valid=pc>=7
    result={}
    def setup(prefix,rows):
        o=score(net,tables,rows)
        z.update({prefix+'_'+k:v for k,v in o.items()})
        return o
    o=setup('first',z['rows'])
    for label,mask in [('eligible',valid),('primary',primary),('allquiet',quiet==1),
            ('forcing_reply',(quiet==1)&~primary),('misc',quiet==0),('mid',(pc>=21)&(pc<=28)),
            ('mid_quiet',primary&(pc>=21)&(pc<=28)),('quiet_deep',primary&(deep==1)),('all_deep',deep==1),
            ('primary_comparable',primary&(ok==1))]:
        result[label]=stats(o,z['prices'][:,int('deep' in label)],z['groups'],mask)
    b=setup('after',z['reply'])
    result['after']=stats(b,-z['prices'][:,0],z['groups'],primary&(ok==1))
    z['leaf']=np.array([q.encode(t) for t in front['fen']],np.int16).reshape(-1,2,36)
    o=setup('leaf',z['leaf'])
    assert np.array_equal(o['parent'],front['product'])
    for k,n in [('sf30',588),('sf120',577)]:
        target=np.array(front[k])
        eligible=abs(target).max(1)<=300
        assert eligible.sum()==n
        result['leaf'+k[2:]]=stats(o,p.gap(target.ravel()),np.asarray(front['group']),eligible,target)
    z['pv']=pv['rows'][837:].reshape(-1,2,36)
    assert len(z['pv'])==len(record)==1536
    o=setup('pv',z['pv'])
    assert np.array_equal(o['parent'],pv['reference'])
    target=pv['sf'][:,:,2]
    result['pv500']=stats(o,p.gap(target.ravel()),np.array([r['frame'] for r in record]),np.ones(len(record),bool),target)
    out=R/'scores.npz'
    with out.open('xb') as fp:np.savez_compressed(fp,**z)
    data=dict(results=result,gate=gate(result),inputs=q.pins,scores=sha(out),
         scale={k:float(1+tables[k][0]/128.) for k in arms},cpu=time.process_time()-start,
         peak_MiB=p.peak_mib(),environment=dict(python=sys.version,chess=chess.__version__,numba=numba.__version__,numpy=np.__version__))
    p.write(R/'result.json',data)
    for k,v in result.items():print(k,v['n'],*[round(v[w]['gain'],4) for w in ('placement','counts','placement_add','counts_add')])
    print(data['gate'],data['cpu'],sha(R/'result.json'))
if __name__=='__main__':run()
