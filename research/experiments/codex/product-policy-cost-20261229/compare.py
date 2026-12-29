"""Recover the live move and reduction encoding independently from archived B menus."""
from pathlib import Path
import sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,D,read,persist,verify,sha,player
from resource_lane import pin
from play import load

def run(name):
    lane=pin(10,False)
    lock=verify([name])
    assert name!='base'
    e,env=load(name)
    import chess,numpy as np,zpolicy
    assert Path(zpolicy.__file__).parent==player(name)
    sys.path.insert(0,str(D/'net4-product-quiet-policy'))
    import menus,quiet
    wts=read(D/'net4-product-policy-search'/'blend.json')['code']
    assert sha(Path(menus.__file__))==wts['input'] and sha(Path(quiet.__file__))==wts['old']
    with np.load(player(name)/'policy.npz',allow_pickle=False) as ar:
        net={k:v.astype(np.int64) for k,v in ar.items()}
    w=net['blend']
    board=np.full(120,-1,np.int8)
    history=e.history
    cont=e.cont
    sqs=21+np.arange(64)%8+np.arange(64)//8*10
    lookup={v:k for k,v in enumerate(sqs)}
    def value(pc):return (0,1,2,2,3,4,5)[pc.piece_type]
    def hidden(side):
        b=chess.Board.empty()
        for i,t in enumerate(sqs):
            pc=int(board[t])
            if pc:b.set_piece_at(i,chess.Piece((pc-1)%6+1,pc<=6))
        h=net['offset'].copy()
        for i,pc in b.piece_map().items():
            hits=b.attackers(not pc.color,i)
            vulnerable=bool(hits) and (not b.attackers(pc.color,i)
                        or min(value(b.piece_at(j)) for j in hits)<value(pc))
            k=pc.piece_type-1+6*(pc.color==bool(side))
            h+=net['embedding'][k*64+(i^(56*side))+768*vulnerable]
        return h.clip(0,512)
    def prob(score):
        x=np.exp((score-score.max())/2048.)
        return np.log(x/x.sum())
    digest=hashlib.sha256()
    events=np.zeros(3,np.int64)
    slots=groups=actions=flagged=0
    for slot,x in menus.roots('B'):
        start,size,ok,*_=menus.menu(x)
        ids=np.flatnonzero(ok)
        if not len(ids):continue
        slots+=1
        for group in ids[np.linspace(0,len(ids)-1,min(4,len(ids)),dtype=int)]:
            i=start[group]
            item=x[i:i+size[group]]
            n=len(item)
            side=int(item[0,4])
            for j,t in enumerate(sqs):board[t]=(item[0,14+j//16]>>(4*(j%16)))&15
            h=hidden(side)
            keys=menus.features(item).astype(np.int64)
            hist=w[keys[:,:6]].sum(1)
            logit=[]
            for row,key in zip(item,keys,strict=True):
                m=int(row[19])
                fr,to=m&127,m>>7&127
                k=int(board[fr])-1-6*side
                assert 0<=k<6 and board[to]==0
                f=lookup[fr]^(56*side)
                t=lookup[to]^(56*side)
                a=k*64+f
                b=k*64+t+384
                cat=(((key[9]-644)*6+(key[10]-680)%6)*7+(key[12]-752)%7)*3+key[14]-836
                raw=(net['proj'][a]+net['proj'][b])@h+net['square'][a]+net['square'][b]
                logit.append(raw+net['delta'][64*f+t]+net['contact'][cat])
                pt=int(board[fr])*120+to
                history[side,fr*120+to]=row[23]
                cont[1,pt]=row[24]
                cont[2,pt]=row[25]
            combined=hist+np.floor(np.asarray(logit)*int(w[-1])/524288.+.5).astype(np.int64)
            diff=prob(combined)-prob(hist)
            signal=(diff>=np.log(3)).astype(int)-(diff<=-np.log(3)).astype(int)
            flags=(keys[:,0]!=0)
            expected=8*combined+2*(1+signal)+flags
            # Leave one already searched quiet and both classes of noisy action alone.
            m=int(item[0,19])
            mv=np.array([m,*item[:,19],m|1<<17,m|5<<14],np.int32)
            sc=np.array([1,*item[:,22],-50000000,-60000000],np.int32)
            before=mv.copy()
            assert zpolicy.guide(board,side,mv,sc,1,n+3,history,cont,1,2)
            assert np.array_equal(mv,before)
            assert sc[[0,n+1,n+2]].tolist()==[1,-50000000,-60000000]
            assert np.array_equal(sc[1:n+1],expected),(slot,group)
            assert np.array_equal(((sc[1:n+1]>>1)&3)-1,signal)
            assert np.array_equal(sc[1:n+1]&1,flags)
            assert min(expected)>-49_900_000 and max(expected)<88_000_000
            digest.update(sc.tobytes())
            events+=np.bincount(signal+1,minlength=3)
            unchanged=sc.copy()
            assert not zpolicy.guide(board,side,mv,sc,n,n+3,history,cont,1,2)
            assert np.array_equal(sc,unchanged)
            actions+=n
            groups+=1
            flagged+=int(flags.sum())
    assert min(events)>0 and flags.size>0 and flagged>0 and slots>50
    result=dict(slots=slots,groups=groups,actions=actions,flags=flagged,signals=events.tolist(),
                sha=digest.hexdigest(),input=lock,lane=lane,environment=env)
    persist(R/f'compare-{name}.json',result)
    print('Production policy comparison',name,groups,actions,events.tolist(),flush=True)

if __name__=='__main__':run(sys.argv[1])
