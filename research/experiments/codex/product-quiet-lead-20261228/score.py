"""Compare first ordinary moves on the unchanged diagnostic split B."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menus import R,Q,store,source,sha,np,read,features,roots,menu,env,SIZE
import chess, hashlib, bisect


def scalar(row):
    side = int(row[4])
    m = int(row[19])
    p = int(row[20])
    k = p-6*side-1
    last = int(row[12])
    prev = int(row[13])
    v = int(row[22])
    n = bisect.bisect_left([30,95,225,450,825,1400,2200,3300,4700,6400,8500,11100,14800,20500],abs(v))+1
    h = 15 + (n if v>0 else -n if v<0 else 0)
    def sq(m):
        return chess.square(m%10-1, m//10-2)
    def rel(s):
        x, y = chess.square_file(s), chess.square_rank(s)
        return (7-y if side else y)*4 + min(x,7-x)
    def at(p,s):
        if p==0:
            return 0
        board=chess.Board(None)
        board.set_piece_at(s,chess.Piece((p-1)%6+1,p<=6))
        return board.attacks_mask(s)
    packed=[(int(row[14+s//16])>>((s%16)*4))&15 for s in range(64)]
    king=packed.index(12-side*6)
    pawns=0
    for s,q in enumerate(packed):
        if q==7-side*6:
            pawns |= at(q,s)
    a,b=sq(m & 127),sq((m>>7)&127)
    assert packed[a]==p and packed[b]==0
    fr,to=1<<a,1<<b
    danger=at(last//120,sq(last%120)) if last>=0 else 0
    align=at(p,b)
    u=int(bool(fr&pawns))+2*bool(danger&fr)+4*(prev==p*120+(m&127))
    t=int(bool(to&pawns))+2*bool(danger&to)+4*(last>=0 and bool(align&(1<<sq(last%120))))+8*bool(align&(1<<king))
    return [h,31+k*31+h,217+k*32+rel(a),409+k*32+rel(b),601+k*8+u,649+k*16+t,745+u%4*4+t%4]


def check():
    assert __debug__
    fit=read(R/'coefficients.json')
    assert fit['input']==sha(Q/'all.json')
    assert fit['code']==source('PLAN.md menus.py quiet.py fit.py')
    w=np.array(fit['coefficients'],dtype=np.int16)
    assert len(w)==SIZE and hashlib.sha256(w.tobytes()).hexdigest()==fit['table_sha256']
    rows=[]
    for slot,full in roots('B'):
        x=full[np.abs(full[:,22])<=49152]
        ix=features(x)
        sample=np.linspace(0,max(0,len(x)-1),min(12,len(x)),dtype=int)
        for j in sample:
            assert scalar(x[j])==ix[j].tolist(),(slot,int(j))
        s=w[ix].sum(1,dtype=np.int32)
        a,n,valid,yes,no=menu(x)
        best=np.lexsort((-s,x[:,39]))[a]
        assert (x[best,39]==x[a,39]).all()
        possible=np.logical_or.reduceat(yes,a)&valid
        old=yes[a]&valid
        new=yes[best]&valid
        rows.append(dict(slot=slot,checks=len(sample),menus=int(valid.sum()),possible=int(possible.sum()),
            changed=int(((best!=a)&valid).sum()),old=int(old.sum()),new=int(new.sum()),
            lost=int((old&~new).sum()),gained=int((new&~old).sum()),
            digest=hashlib.sha256(s.tobytes()).hexdigest()))
    assert len(rows)==120
    totals={k:sum(r[k] for r in rows) for k in rows[0] if k not in ('slot','digest')}
    assert totals['new']-totals['old']==totals['gained']-totals['lost']
    a=np.array([[r['new']-r['old'],r['possible']] for r in rows],np.float64)
    boot=np.random.default_rng(28122692).multinomial(120,[1/120]*120,size=20000)@a
    assert (boot[:,1]>0).all()
    report=dict(totals=totals,change_points=100*a[:,0].sum()/a[:,1].sum(),
        paired_95_points=np.quantile(100*boot[:,0]/boot[:,1],[.025,.975]).tolist(),
        env=env(),code=source('score.py coefficients.json'),rows=rows)
    store(R/'diagnostic.json',report)
    print(totals,report['change_points'],report['paired_95_points'])

if __name__=='__main__':
    check()
