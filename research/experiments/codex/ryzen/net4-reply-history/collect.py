from make import *
from archive import prime,parse
import numpy as np
def prime_t(e,c):
    e.new_game();e.sinfo[:]=0;e.last_move=0
    v=c['case'];prime=[]
    for j,f in enumerate(v['prefix']):
        if f.split()[1]==v['fen'].split()[1] and len(v['prefix'])-j<=6:
            m,s,d=e.search(f,60000,60000,max_depth=8,allow_rescue=False)
            prime.append([m,s,d,e.last_info['stats']['nodes']])
        else:e.set_position(f)
    return prime,lambda:e.search(v['fen'],60000,60000,max_depth=c['known'][-1]['depth'],allow_rescue=False)
def worker(i,arm,keys):
    e=engine(arm,i)
    import zsearch as z,zboard as zb
    plan=read(W/'plan.json');cases=read(W/'cases.json')
    assert all(sha(W/f)==v for f,v in plan['files'].items()) and all(sha(P/f)==v for f,v in plan['parent'].items())
    buf=np.zeros(345000,dtype=np.int64)
    for k in keys:
        c=cases[k];v=c['case'];target=v['played']
        assert arm==v['arm']
        arc=k.startswith('g')
        prior,run=prime.run_case(int(k[1:]),v,c['game'],plan) if arc else prime_t(e,c)
        logs=[];orig=z.negamax
        def call(*args):
            s=args[9];buf[:65]=s[:65];buf[65:128]=0;buf[70]=1
            buf[128:25000]=0
            score=int(orig(*args[:9],buf,*args[10:]))
            s[:65]=buf[:65]
            assert buf[71]<16000 and buf[65]<768
            stages=parse(buf)
            roots=[j for j,x in enumerate(stages) if x['move']==target]
            rows=[]
            for x in buf[25000:25000+20*buf[71]].reshape(-1,20):
                if x[0] not in roots:continue
                y=list(map(int,x))
                for q in [1,17]:y[q]=zb.move_to_uci(y[q]) if y[q] else None
                rows.append(y)
            d,l,h=args[6:9]
            logs.append(dict(depth=int(d),lo=int(l),hi=int(h),score=score,stop=int(s[1]),accepted=bool(not s[1] and l<score<h),best=zb.move_to_uci(int(s[3])) if s[3] else None,nodes=int(s[0]),stages={str(j):stages[j] for j in roots},rows=rows))
            return score
        z.negamax=call
        try:res=run()
        finally:z.negamax=orig
        if arc:assert res[-1],k
        its=[{q:r[q] for q in ['move','score_cp','nodes','depth']} for r in e.last_info['iterations']]
        if not arc:assert its==c['known'],k
        assert all(x['exact'] for x in prior) if arc else len(prior)==3
        start=max(i for i,r in enumerate(logs) if r['depth']==1)
        logs=logs[start:]
        accepted=[dict(move=x['best'],score_cp=x['score'],nodes=x['nodes'],depth=x['depth']) for x in logs if x['accepted']]
        assert accepted==its,(k,accepted[-1],its[-1])
        write(W/f'raw/trace-{k}.json',dict(plan=sha(W/'plan.json'),key=k,prime=prior,iterations=its,calls=logs))
        print(k,len(prior),its[-1],flush=True)
def dispatch(jobs,src):
    def lane(v):
        i,d=v
        for a,keys in d.items():
            if keys:subprocess.run([sys.executable,'-B',src,str(i),a,*keys],check=True)
    with concurrent.futures.ThreadPoolExecutor(6) as ex:list(ex.map(lane,enumerate(jobs)))
if __name__=='__main__':
    if len(sys.argv)>1:worker(int(sys.argv[1]),sys.argv[2],sys.argv[3:])
    else:dispatch(read(W/'plan.json')['jobs'],__file__)

