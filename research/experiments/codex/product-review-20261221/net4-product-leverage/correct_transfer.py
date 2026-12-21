"""Correct the original sign of the game assessments using archived data only.
The original weights, positions, reports and sealed manifests remain unchanged.
"""
import sys
import numpy as np
import chess
from games import R,D,sha,read,emit
from opportunities import inputs
T=D/'net4-product-transfer'
assert sha(T/'evidence-sha256.json')=='ad7d1132cedcce67a23cadfd1daa226d7289dd0f81247e689d5aa5bb0d00176c'
for k,h in read(T/'evidence-sha256.json').items():assert sha(T/k)==h,k
sys.path.insert(0,str(T))
import transfer
assert transfer.R==T and sha(T/'transfer.py')=='e39ff900ed47f43c7f7cc7ba7cf7f6ca5da10e71494157c05dd2acc7984db79b'
keys=('parent','placement','placement_add','counts','counts_add')
def cost_by_move(v,score,turn):
    # The original player minimizes the opponent's score, maximizes their own.
    winners=v==np.where(turn[:,None],v.max(axis=1)[:,None],v.min(axis=1)[:,None])
    penalty=np.stack([np.maximum(score,0),np.maximum(-score,0)],axis=1)
    return (winners*penalty).sum(1)/winners.sum(1)
def test():
    for turn in (False,True):
        v=np.asarray([[20,40],[20,40],[40,20],[40,20],[20,20]])*(1 if turn else -1)
        score=np.array([16,-16,16,-16,-16])
        assert cost_by_move(v,score,np.full(len(v),turn)).tolist()==[0,16,16,0,8]
def main():
    assert __debug__
    test()
    prev=read(T/'result.json')
    raw=np.load(T/'scores.npz')
    z={k:raw[k] for k in raw.files}
    lines,_=inputs()
    pc,quiet,reply,ok,deep=z['tags'].T
    primary=(quiet*reply).astype(bool)
    labels=np.zeros_like(z['prices'],dtype=int)
    orig=[]
    for j,i in enumerate(z['id']):
        x=lines[i]
        root=chess.Board(x['decision']['fen'])
        orig.append(int(not root.turn))
        for k,m in enumerate(('played','alt')):
            pv=x['first'][m]['pv']
            child=root.copy(stack=False)
            assert pv[0]==(x['decision']['move'] if k==0 else x['alt'])
            child.push_uci(pv[0])
            assert child.turn!=root.turn and int(not child.turn)==z['rows'][j,k,35]
            assert np.array_equal(transfer.q.encode(child.fen()),z['rows'][j,k])
            if ok[j]:
                child.push_uci(pv[1])
                assert child.turn==root.turn and int(not child.turn)==z['reply'][j,k,35]
                assert np.array_equal(transfer.q.encode(child.fen()),z['reply'][j,k])
        for k,t in enumerate(['first','second']):
            if t not in x:continue
            a,b=(min(300,max(-300,x[t][w]['cp'])) for w in ('played','alt'))
            labels[j,k]=min(300,max(-300,b-a))
    assert np.array_equal(labels,z['prices'])
    orig=np.asarray(orig)
    masks={'eligible':pc>=7,'primary':primary,'allquiet':quiet==1,'forcing_reply':(quiet==1)&~primary,
           'misc':quiet==0,'mid':(pc>=21)&(pc<=28),'mid_quiet':primary&(pc>=21)&(pc<=28),
           'quiet_deep':primary&(deep==1),'all_deep':deep==1,'primary_comparable':primary&(ok==1),
           'after':primary&(ok==1)}
    keep=('leaf30','leaf120','pv500')
    corrected={k:prev['results'][k] for k in keep}
    examples={}
    for label,mask in masks.items():
        after=label=='after'
        values={k:z[('after_' if after else 'first_')+k] for k in keys}
        price=labels[:,int('deep' in label)]
        # Convert the original mover's grade to the player in the stored board.
        target=price if after else -price
        out=transfer.stats(values,target,z['groups'],mask)
        same=z['reply' if after else 'rows'][:,:,35]==orig[:,None]
        assert (same[mask]==after).all()
        # Independent UCI move-level regret with both sides handled explicitly.
        allcosts={}
        for k in keys:
            a=cost_by_move(values[k][mask],price[mask],same[mask,0])
            allcosts[k]=a
            assert out[k]['cost']==a.mean()
            assert abs(out[k]['cost']+prev['results'][label][k]['cost']-np.abs(price[mask]).mean())<1e-12
            assert out[k]['gain']==-prev['results'][label][k]['gain']
            assert np.allclose(out[k]['ci'],-np.array(prev['results'][label][k]['ci'])[::-1],atol=1e-11,rtol=0)
        for k in keys:
            diff=allcosts['parent']-allcosts[k]
            assert out[k]['gain']==diff.mean()
            assert out[k]['better']==int((diff>0).sum()) and out[k]['worse']==int((diff<0).sum())
        if label=='primary':
            for isblack in (0,1):
                j=int(np.flatnonzero(mask&(orig==isblack)&(price>=20)&(values['parent'][:,1]<values['parent'][:,0]))[0])
                x=lines[z['id'][j]]
                examples['black' if isblack else 'white']=dict(game=x['round'],ply=x['decision']['ply'],fen=x['decision']['fen'],
                    played=x['decision']['move'],alt=x['alt'],child_side_scores=values['parent'][j].tolist(),
                    mover_teacher_gap=int(price[j]),correct_choice='alt')
        corrected[label]=out
    assert set(corrected)==set(prev['results'])
    decision=transfer.gate(corrected)
    output=dict(parent=sha(T/'result.json'),raw=sha(T/'scores.npz'),changed=list(masks),
        carried_forward=keep,results=corrected,gate=decision,examples=examples,script=sha(R/'correct_transfer.py'))
    emit('corrected-transfer.json',output)
    for k in ['primary','eligible','after','quiet_deep','leaf120','pv500']:
        a=corrected[k];print(k,a['n'],round(a['parent']['cost'],4),*((r,round(a[r]['gain'],4),np.round(a[r]['ci'],4).tolist()) for r in ('placement','counts')))
    print(decision,examples)
if __name__=='__main__':main()
