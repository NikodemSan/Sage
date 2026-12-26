"""Independent python-chess attacks, sparse sign, dense solve and regret checks."""
from collections import Counter
import features as ft
import panels as p
import numpy as np
import chess

def pieces(row,kind):
    b=chess.Board(None)
    for x in row[:32].tolist():
        if x==768:
            break
        b.set_piece_at(x%64,chess.Piece(1+x//64%6,x<384))
    b.turn=not bool(row[35])
    assert (b.king(True),b.king(False))==(row[34]&255,row[34]>>8)
    if not b.turn:
        b=b.mirror()
    def index(s,m):
        return s+64*(m.piece_type-1+6*int(not m.color))
    out=Counter()
    for j,view in enumerate((b,b.mirror())):
        square=view.king(True)
        bucket=2*(chess.square_rank(square)//2)+int(chess.square_file(square)>=4)
        for sq,pc in view.piece_map().items():
            out[769+6144*j+768*bucket+index(sq,pc)]+=1
    def under(side,sq):
        attackers=b.attackers(side,sq)
        if kind=='short':
            return any(b.piece_type_at(origin) in (chess.PAWN,chess.KNIGHT) for origin in attackers)
        return bool(attackers)
    counts=np.zeros((2,4),np.int64)
    for sq,pc in b.piece_map().items():
        x=index(sq,pc)
        out[1+x]+=1
        if kind=='placement' or pc.piece_type==chess.KING:
            continue
        tag=int(under(pc.color,sq))+2*int(under(not pc.color,sq))
        counts[int(not pc.color),tag]+=1
        if tag:
            out[13056+3*(x//64)+tag]+=1
            out[13092+3*x+tag]+=1
    return out,counts

def verify_features(rows):
    pairs=len(rows)//2
    gap=np.arange(pairs,dtype=np.float64)-pairs/2
    assert set(rows[:,35])=={0,1}
    swap=np.ascontiguousarray(rows.reshape(-1,2,36)[:,::-1,:]).reshape(-1,36)
    result={}
    for k in ft.KINDS:
        fwd,info=ft.design(rows,gap,k)
        rev,info2=ft.design(swap,-gap,k)
        assert info==info2
        counts=np.zeros((2,4),np.int64)
        changed=0
        for i in range(pairs):
            a,ac=pieces(rows[2*i],k)
            b,bc=pieces(rows[2*i+1],k)
            counts+=ac+bc
            b.subtract(a)
            want={j:n for j,n in b.items() if n}
            want[0]=gap[i]/128.
            changed+=any(j>=13057 for j in want)
            for (ix,v,ptr,n),sign in [(fwd,1),(rev,-1)]:
                lo,hi=ptr[i:i+2]
                assert hi-lo==len(want)
                assert dict(zip(ix[lo:hi],v[lo:hi]*sign,strict=True))==want
        assert counts.tolist()==info['status'] and changed==info['marked_differences']
        result[k]=info
    return result

def verify_solver(rows,prior):
    yt=np.sin(prior/10.)+np.arange(len(prior))/len(prior)
    report={}
    for k in ft.KINDS:
        block,_=ft.design(rows,prior,k)
        x,v,ptr,n=block
        mat=np.zeros((len(yt),n),np.float64)
        for j in range(len(yt)):
            s=slice(ptr[j],ptr[j+1])
            mat[j,x[s]]=v[s]
        # Independently solve the much smaller dual system.
        w=mat.T @ np.linalg.solve(mat @ mat.T+128.*np.eye(len(yt)),yt)
        trial,stats=ft.solve(block,yt)
        assert np.allclose(mat @ trial,ft.predict(*block,trial),rtol=0,atol=1.e-10)
        diff=float(abs(mat @ (trial-w)).max())
        assert diff<.0001
        report[k]=dict(n=len(yt),iterations=stats['iterations'],max_deviation=diff)
    return report

def regret(x,y):
    # x,y are candidate differences for the child side. The original mover
    # chooses child two at a negative gap. The teacher supplies the penalty.
    pick2=x<0
    tied=x==0
    loss=np.where(pick2,np.maximum(y,0),np.maximum(-y,0))
    return np.where(tied,.5*abs(y),loss)

def replay():
    from study import ARMS,SEED,DRAWS
    assert __debug__
    a=p.inputs()
    result=p.read(p.R/'result.json')
    assert result['check']==p.sha(p.R/'check.json')
    assert p.q.pins==p.read(p.R/'check.json')['inputs']
    for k,h in result['outputs'].items():
        assert p.sha(p.R/k)==h
    with np.load(p.R/'weights.npz',allow_pickle=False) as z:
        weights=dict(z)
    with np.load(p.R/'predictions.npz',allow_pickle=False) as z:
        pred=dict(z)
    assert set(weights)==set(ft.KINDS)
    for data,baseline in [('ev',a['start']),('played',a['prior'])]:
        assert np.array_equal(pred[data+'_parent'],baseline)
        for k,w in weights.items():
            b,info=ft.design(a[data],baseline,k)
            assert info==result['models'][k]['tests'][data]
            ix,v,ptr,n=b
            ref=baseline+np.add.reduceat(w[ix]*v,ptr[:-1])
            assert np.allclose(ref,pred[data+'_'+k],rtol=0,atol=1e-9)
    total=0
    assert regret(np.array([-1,-1,1,1,0]),np.array([-20,20,-20,20,20])).tolist()==[0,20,20,0,10]
    for key,data,idx,y,groups,pc in p.panels(a):
        costs={}
        for k in ARMS:
            x=pred[data+'_'+k][idx]
            costs[k]=regret(x,y)
            assert np.array_equal(costs[k],regret(-x,-y))
            if data=='played':
                # Negate the teacher back to the original mover and use
                # explicit chosen move columns against that mover's prices.
                original=a['games']['prices'][idx,int(key=='quiet_deep')].astype(float)
                both=np.stack([np.zeros_like(x),x],axis=1)
                best=both==both.min(1)[:,None]
                regrets=np.stack([np.maximum(original,0),np.maximum(-original,0)],axis=1)
                assert np.array_equal(costs[k],(best*regrets).sum(1)/best.sum(1))
        for part,mask in [('all',pc>0),('21-28',(pc>=21)&(pc<=28)),('29-32',pc>=29),('7-20',pc<=20)]:
            if not mask.any():
                continue
            r=result['analysis'][key][part]
            assert r['n']==mask.sum()
            levels,ix=np.unique(groups[mask],return_inverse=True)
            assert r['keys']==levels.tolist()
            assert r['sizes']==np.bincount(ix).tolist()
            for k in ARMS:
                total+=1
                assert r[k]['cost']==costs[k][mask].mean()
                assert r[k]['totals']==np.bincount(ix,weights=costs[k][mask]).tolist()
                for ref,gain in r[k]['gain'].items():
                    v=(costs[ref]-costs[k])[mask]
                    assert v.mean()==gain['mean'] and (v>0).sum()==gain['better'] and (v<0).sum()==gain['worse']
            if part=='all' and key=='archive':
                for k in ('short','full'):
                    delta=(costs['placement']-costs[k])[mask]
                    sums=np.bincount(ix,weights=delta)
                    counts=np.bincount(ix)
                    n=len(levels)
                    sample=np.random.default_rng(SEED).integers(n,size=(DRAWS,n))
                    ci=np.quantile(sums[sample].sum(1)/counts[sample].sum(1),[.025,.975])
                    assert np.allclose(ci,r[k]['gain']['placement']['ci'],atol=1.e-12,rtol=0)
    data=result['analysis']
    for k in ('short','full'):
        def lift(tag,ref='placement',part='all'):
            t=data[tag][part]
            return t[ref]['cost']-t[k]['cost']
        lower=data['archive']['all'][k]['gain']['placement']['ci'][0]
        common=lower>0 and lift('archive',part='21-28')>0
        if k=='short':
            passed=(common and lift('archive')>=.20 and lift('500k')>=-.30 and
                    lift('primary')>0 and lift('primary','parent')>=.25)
        else:
            passed=(common and lift('archive')>=.40 and lift('500k')>=0 and lift('archive','short')>=.15
                    and lift('primary')>=.10 and lift('primary','parent')>=.30)
        assert passed==result['decision'][k]['price_implementation']
    p.output('verified.json',dict(result=p.sha(p.R/'result.json'),cost_checks=total,
             independent_regret=True,groups_and_primary_intervals=True,decision=result['decision']))
    print('Independent costs checked',total,'decision',result['decision'])

if __name__=='__main__':
    replay()
