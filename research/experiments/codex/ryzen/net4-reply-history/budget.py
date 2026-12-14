"""Spend unused nodes for all active arms with remaining budget."""
from live import *
def need(r,b):
    return not r.get('inactive') and not r['stop'] and r['nodes']<b['nodes']
def work(i,arm,keys):
    e=engine(arm,i)
    p=read(W/'budget.json')
    assert p['script']==sha(Path(__file__)) and p['live']==sha(W/'live.py')
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    for k in keys:
        t=read(W/f'raw/trace-{k}.json')
        c=cases[k];v=c['case'];last=t['iterations'][-1]
        assert v['arm']==arm
        prior,_=prime.run_case(int(k[1:]),v,c['game'],read(W/'plan.json')) if k[0]=='g' else prime_t(e,c)
        assert prior==t['prime']
        arrays={f:getattr(e,f).copy() for f in read(W/'plan.json')['state']}
        hashes=list(e.game_hashes);lm=e.last_move
        out={}
        old=read(W/f'raw/live-{k}.json')['results']
        for policy in p['arms'][k]:
            for f,arr in arrays.items():getattr(e,f)[:]=arr
            e.game_hashes=list(hashes);e.last_move=lm
            res=trial(e,v['fen'],last['nodes'],last['depth']+12,policy)
            assert res['calls'][:last['depth']]==old[policy]['calls']
            assert json.loads(json.dumps(res['used'][:len(old[policy]['used'])]))==old[policy]['used']
            assert res['nodes']==last['nodes']+1 and res['stop'],(k,policy,res['nodes'])
            out[policy]=res
        write(W/f'raw/budget-{k}.json',dict(key=k,plan=sha(W/'budget.json'),results=out))
        print(k,[(q,r['move'],r['depth']) for q,r in out.items()],flush=True)
        del arrays,_
if __name__=='__main__':
    if len(sys.argv)>1:work(int(sys.argv[1]),sys.argv[2],sys.argv[3:])
    else:
        cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
        loads=[0]*6;jobs=[{} for _ in loads]
        arms={};cost={}
        for k,c in cases.items():
            old=read(W/f'raw/live-{k}.json')['results']
            select=[a for a,r in old.items() if need(r,old['base'])]
            if not select:continue
            arms[k]=select
            t=read(W/f'raw/trace-{k}.json')
            cost[k]=sum(x['replay']['nodes'] if k.startswith('g') else x[3] for x in t['prime'])+len(select)*t['iterations'][-1]['nodes']
        for k in sorted(cost,key=cost.get,reverse=True):
            arm=cases[k]['case']['arm']
            i=min(range(6),key=lambda j:loads[j]+(0 if arm in jobs[j] else 2000000))
            jobs[i].setdefault(arm,[]).append(k);loads[i]+=cost[k]
        write(W/'budget.json',dict(script=sha(Path(__file__)),live=sha(W/'live.py'),jobs=jobs,loads=loads,arms=arms,design='Post hoc sensitivity after seeing results. Remove depth ceiling for all active arms with nodes left, exact completed prefix required and stop at N+1. Unchanged grading including partial choices.'))
        print(loads,len(arms),flush=True)
        dispatch(jobs,__file__)

