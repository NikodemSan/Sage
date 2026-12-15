from build import *
import time,chess
def parse(s):
    import zboard as zb
    rows=[]
    for i in range(int(s[65])):
        v=dict(zip(fields,map(int,s[128+32*i:128+32*i+len(fields)]),strict=True))
        for k in ('move','reply','ttm','incumbent'):
            v[k]=zb.move_to_uci(v[k]) if v[k] else None
        rows.append(v)
    return rows
def timed(c,e):
    e.new_game();e.sinfo[:]=0;e.last_move=0
    case=c['case'];prime=[]
    def run(fen,d):
        return e.search(fen,90000,90000,max_depth=d,allow_rescue=False,watch=(0,0,c['policy'],0))
    for j,fen in enumerate(case['prefix']):
        if fen.split()[1]==case['fen'].split()[1] and len(case['prefix'])-j<=6:
            m,s,h=run(fen,8)
            prime.append([m,s,h,e.last_info['stats']['nodes']])
        else:e.set_position(fen)
    assert prime==c['prime']
    return prime,lambda:run(case['fen'],c['depth'])
def fingerprint(args):
    return {str(i):hashlib.sha256(x.tobytes() if i!=11 else memoryview(x)).hexdigest() for i,x in enumerate(args) if hasattr(x,'shape') and i!=10}
class Recorder:
    def __init__(self,d):
        import zsearch as zs
        self.depth=d;self.orig=zs.negamax;self.calls=[];self.saved=None
    def __call__(self,*args):
        d,al,be,s=args[6:10];s[65:]=0
        if d==self.depth:
            self.saved=None
            self.saved=tuple(v.copy() if hasattr(v,'shape') and (i<=19 or i==23) else v for i,v in enumerate(args))
        score=int(self.orig(*args))
        if d>=self.depth-4:
            self.calls.append(dict(depth=d,alpha=al,beta=be,score=score,stopped=int(s[1]),stages=parse(s)))
        return score
    def experiment(self,rows,idx,mode):
        args=tuple(v.copy() if hasattr(v,'shape') and (i<=19 or i==23) else v for i,v in enumerate(self.saved))
        s=args[9];args[10][0]=time.perf_counter()+90
        s[12]=0;s[66]=idx+1;s[67]=mode
        self.orig(*args)
        assert s[68]==1 and s[65]==idx+1
        trace=parse(s)
        assert trace[:-1]==rows[:idx]
        current=trace[-1]
        assert all(current[k]==rows[idx][k] for k in fields[:8]+['before','incumbent','history','movescore','ttm','ttd','tts','flag'])
        if mode==0:assert current==rows[idx],(current,rows[idx])
        return current
def worker(lane,keys):
    p=read(R/'plan.json')
    assert all(sha(R/k)==v for k,v in p['hashes'].items())
    tasks=read(R/'cases.json')
    arms={tasks[k]['case'].get('arm','pin') for k in keys}
    assert len(arms)==1
    e=launch(arms.pop(),lane)
    import zsearch as zs,prime
    for key in keys:
        c=tasks[key];case=c['case'];arch=key.startswith('g')
        if arch:
            target=case['logged']['response']['depth'];moves=[case['played'],case['preferred']]
            prior,run=prime.run_case(int(key[1:]),case,c['game'],p)
        else:
            target=c['depth'];moves=list(c['ref'])
            prior,run=timed(c,e)
        rec=Recorder(target);zs.negamax=rec
        try:out=run()
        finally:zs.negamax=rec.orig
        if arch:
            o,used,exact=out
            assert exact
            its=o['info']['iterations']
            result={k:o[k] for k in ['move','score','depth']};result['nodes']=o['info']['stats']['nodes']
        else:
            its=e.last_info['iterations']
            assert [{k:v[k] for k in c['known'][0]} for v in its]==c['known']
            result=dict(move=out[0],score=out[1],depth=out[2],nodes=e.last_info['stats']['nodes'])
        last=[v for v in rec.calls if v['depth']==target][-1]
        assert not last['stopped'] and last['alpha']<last['score']<last['beta']
        assert its[-1]['depth']==target and its[-1]['score_cp']==last['score']
        rows=last['stages']
        assert rows[-1]['after']==its[-1]['nodes']
        probes=[]
        for u in sorted(set(moves+[its[-1]['move']])):
            indices=[j for j,r in enumerate(rows) if r['move']==u]
            assert indices,(key,u)
            for j in sorted({indices[0],indices[-1]}):
                base=rows[j]
                modes=[0,3]+([1,2] if base['actual']<base['full'] else [])+([4] if base['cut'] else [])
                v={str(m):rec.experiment(rows,j,m) for m in modes}
                probes.append(dict(index=j,move=u,arms=v))
                print(key,u,base['stage'],base['rank'],base['red'],base['alpha'],[(k,a['score'],a['reply']) for k,a in v.items()],flush=True)
        write(R/f'raw/{key}.json',dict(plan=sha(R/'plan.json'),id=key,prime=prior,original=result,iterations=its,trace=rec.calls,
              weights=sha(Path(zs.__file__).parent/'weights.npz'),probes=probes,state=fingerprint(rec.saved)))
        del rec,run
def batch(jobs):
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda v:subprocess.run([sys.executable,'-B',__file__,str(v[0]),*v[1]],check=True),jobs))
if __name__=='__main__':
    if sys.argv[1]=='twic':
        batch([(i,[f't{k}-{a}-{d}' for d in ([18,19] if k==10 else [15,19])]) for i,(k,a) in enumerate([(10,0),(10,4),(61,0),(61,4)],1)])
    elif sys.argv[1]=='archives':batch(enumerate(read(R/'plan.json')['lanes']))
    else:worker(int(sys.argv[1]),sys.argv[2:])

