"""Replay-only selection. Choose using completed iterations of this arm, never a reference move."""
from collect import *
import chess
def pick(history):
    d,root,best,options=history[-1]
    if d<11 or not best:return {}
    prior=next((x[2] for x in history[-5:-1][::-1] if x[1]==root and x[2] and x[2]!=best),None)
    options=[r for r in options if r['move']!=best]
    candidates=[r for r in options if r['stage']==1 and 0<=r['gap']<=10 and r['miss']>=0]
    out={}
    if prior:out['former']=prior
    if candidates:
        out['near']=min(candidates,key=lambda r:(r['gap'],r['rank']))['move']
        out['first']=options[0]['move']
    return out
def trial(e,fen,cap,depth,policy):
    import zboard as zb,zsearch as z
    hist=[];used=[];calls=[];orig=z.negamax
    buf=np.zeros(345000,dtype=np.int64)
    def hook(*a):
        s=a[9];buf[:65]=s[:65];buf[65:128]=0;buf[70]=1;buf[128:25000]=0
        buf[14:17]=0
        d,l,h=map(int,a[6:9])
        want=pick(hist).get(policy) if hist else None
        if want:
            root=hist[-1][1]
            assert d==hist[-1][0]+1
            b=chess.Board(fen);b.push_uci(root)
            assert chess.Move.from_uci(want) in b.legal_moves
            bd=e.bd.copy();st=e.st.copy();tmp=e.mvbuf[0].copy()
            zb.set_fen(bd,st,b.fen())
            key=int(zb.compute_hash(bd,st))
            if key>=2**63:key-=2**64
            n=zb.gen_moves(bd,st,tmp,False)
            move,=[int(m) for m in tmp[:n] if zb.move_to_uci(m)==want]
            buf[14:17]=[key,move,1]
        n0=int(s[0])
        score=int(orig(*a[:9],buf,*a[10:]))
        s[:65]=buf[:65]
        assert buf[71]<16000 and buf[65]<768
        stages=parse(buf)
        rr=buf[25000:25000+20*buf[71]].reshape(-1,20)
        if want:
            hits=[j for j,r in enumerate(stages) if r['move']==root]
            sel=[(int(r[0]),int(r[2]),int(r[3])) for r in rr if r[0] in hits and r[1]==move]
            assert all(x[1]==1 for x in sel)
            used.append(dict(d=d,root=root,want=want,n0=n0,searched=sel,found=len(hits),stop=int(s[1])))
        rb=zb.move_to_uci(int(s[3])) if s[3] else None
        if not s[1] and l<score<h:
            j=max(j for j,r in enumerate(stages) if r['move']==rb)
            r=stages[j]
            assert r['score']==score
            reply=r['reply']
            opts=[dict(move=zb.move_to_uci(int(x[1])),rank=int(x[2]),stage=int(x[3]),gap=int(-score-x[10]),miss=int(x[8]-x[10])) for x in rr if x[0]==j]
            hist.append((d,rb,reply,opts))
            calls.append(dict(depth=d,move=rb,reply=reply,score_cp=score,nodes=int(s[0]),nominees=pick(hist),options=opts if policy=='base' else []))
        return score
    z.negamax=hook
    try:m,s,d=e.search(fen,60000,90000,max_depth=depth,allow_rescue=False,node_cap=cap+1)
    finally:z.negamax=orig
    info=e.last_info
    assert info['stats']['nodes']<=cap+1
    return dict(move=m,score=s,depth=d,nodes=info['stats']['nodes'],stop=info['stats']['stop'],partial=info['partial_iteration_used'],used=used,calls=calls)
def work(i,arm,keys):
    e=engine(arm,i)
    p=read(W/'live.json');cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    assert p['script']==sha(Path(__file__))
    for k in keys:
        t=read(W/f'raw/trace-{k}.json')
        c=cases[k];v=c['case'];last=t['iterations'][-1]
        assert v['arm']==arm
        prior,_=prime.run_case(int(k[1:]),v,c['game'],read(W/'plan.json')) if k[0]=='g' else prime_t(e,c)
        assert prior==t['prime']
        arrays={f:getattr(e,f).copy() for f in read(W/'plan.json')['state']}
        hashes=list(e.game_hashes);lm=e.last_move
        out={}
        for policy in ['base','near','first','former']:
            if policy!='base' and not any(policy in r['nominees'] for r in out['base']['calls'][:-1]):
                out[policy]=dict(inactive=True);continue
            for f,arr in arrays.items():getattr(e,f)[:]=arr
            e.game_hashes=list(hashes);e.last_move=lm
            res=trial(e,v['fen'],last['nodes'],last['depth'],policy)
            if policy=='base':
                assert [{q:r[q] for q in last} for r in res['calls']]==t['iterations'],k
                assert res['move']==v['played']
            else:
                assert res['used']
                first=res['used'][0]['d']
                assert all(all(res['calls'][j][q]==t['iterations'][j][q] for q in last) for j in range(first-1))
            out[policy]=res
        write(W/f'raw/live-{k}.json',dict(key=k,plan=sha(W/'live.json'),results=out))
        print(k,[(q,r.get('move'),r.get('depth')) for q,r in out.items()],flush=True)
        del arrays,_
if __name__=='__main__':
    if len(sys.argv)>1:work(int(sys.argv[1]),sys.argv[2],sys.argv[3:])
    else:
        cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
        loads=[0]*6;jobs=[{} for _ in loads]
        cost={}
        for k,c in cases.items():
            t=read(W/f'raw/trace-{k}.json')
            cost[k]=sum(x['replay']['nodes'] if k.startswith('g') else x[3] for x in t['prime'])+4*t['iterations'][-1]['nodes']
        for k in sorted(cost,key=cost.get,reverse=True):
            arm=cases[k]['case']['arm']
            i=min(range(6),key=lambda j:loads[j]+(0 if arm in jobs[j] else 2000000))
            jobs[i].setdefault(arm,[]).append(k);loads[i]+=cost[k]
        write(W/'live.json',dict(script=sha(Path(__file__)),jobs=jobs,loads=loads,design='Exploratory live test after viewing discovery traces. Same histories, completed depth ceiling and N+1 stop per position, allow natural partial move. From D12 promote at ply one for the prior winning root only. Near uses the closest failed full-depth scout within 10 of the final reply score, tie by rank. First chooses the first nonwinner on the same opportunity criterion. Former chooses the latest other winning reply to that root from four depths before the previous iteration. All aspiration attempts use the same nominee until accepted. Pilot only. Grade all changed choices under identical forced D20/22 conditions. A gain or loss needs 40 cp both depths. Require positive net in archive and TWIC, no material control losses and advantage over first as evidence for near.'))
        print(loads,flush=True)
        dispatch(jobs,__file__)

