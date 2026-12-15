"""After the decision gate, distinguish learned state effects from current search."""
from grade import *
from bench import start_engine
from pathlib import Path

def freeze():
    data,_=pairs()
    cases=sorted({v['index'] for v in read('summary.json')['results'] if v['sign']})
    assert cases==[7,10,61,77,78,92,107]
    tasks=[]
    for i in cases:
        d=min(data[i,r][a]['depth'] for a in ARMS for r in (0,1))
        moves=[data[i,0][a]['move'] for a in ARMS]
        tasks.append(dict(index=i,depth=d,forced=moves if i in (10,61) else []))
    write('cross-plan.json',dict(tasks=tasks,script=sha(Path(__file__)),primary=sha(ROOT/'summary.json'),deep=sha(ROOT/'deeper.json'),
        design='Post hoc. Cross ordinary or quiet-only LMP at the three prior searches and current decision. Read common minimum completed depth and one extra. Verify ordinary and changed diagonal iteration records through overlapping completed depths. Independently force the two moves for C00 and E91 at common depth in all four arms. No strength claim.'))

def worker(lane):
    pin(lane)
    p=read('cross-plan.json')
    assert p['script']==sha(Path(__file__)) and p['primary']==sha(ROOT/'summary.json') and p['deep']==sha(ROOT/'deeper.json')
    engine,_=start_engine('trace')
    data,_=pairs()
    cases=read('timed-cases.json')
    for job in p['tasks'][lane::6]:
        i=job['index'];d=job['depth'];c=cases[i]
        results=[]
        for early in [0,4]:
            for now in [0,4]:
                for force in ['']+job['forced']:
                    engine.new_game();engine.sinfo[:]=0;engine.last_move=0
                    prime=[]
                    for k,fen in enumerate(c['prefix']):
                        if fen.split()[1]==c['fen'].split()[1] and len(c['prefix'])-k<=6:
                            m,s,h=engine.search(fen,60000,60000,max_depth=8,allow_rescue=False,watch=(0,0,early,0))
                            assert not engine.last_info['stats']['stop']
                            prime.append([m,s,h,engine.last_info['stats']['nodes']])
                        else:engine.set_position(fen)
                    limit=d+int(not force)
                    m,s,h=engine.search(c['fen'],60000,60000,max_depth=limit,allow_rescue=False,watch=(0,0,now,0),forced=force)
                    assert h==limit and not engine.last_info['stats']['stop'] and (not force or m==force)
                    its=[{k:v[k] for k in ('move','score_cp','nodes','depth')} for v in engine.last_info['iterations']]
                    assert len(prime)==3 and its[-1]['depth']==limit
                    if early==now and not force:
                        for rep in range(2):
                            a=data[i,rep][ARMS[now//4]]['iterations']
                            n=min(len(a),len(its))
                            assert n>=d and its[:n]==a[:n],(i,early,rep)
                    results.append(dict(early=early,now=now,forced=force,prime=prime,iterations=its))
        write(f'raw/cross-{i}.json',dict(index=i,depth=d,plan=sha(ROOT/'cross-plan.json'),rows=results))
def check():
    p=read('cross-plan.json');data,_=pairs()
    assert p['script']==sha(Path(__file__)) and p['primary']==sha(ROOT/'summary.json') and p['deep']==sha(ROOT/'deeper.json')
    for t in p['tasks']:
        i=t['index'];d=t['depth'];v=read(f'raw/cross-{i}.json')
        assert v['index']==i and v['plan']==sha(ROOT/'cross-plan.json')
        assert len(v['rows'])==4*(1+len(t['forced']))
        for early in [0,4]:
            group=[a for a in v['rows'] if a['early']==early]
            assert all(a['prime']==group[0]['prime'] for a in group)
            for now in [0,4]:
                opts={a['forced']:a['iterations'] for a in group if a['now']==now}
                assert set(opts)==set(['']+t['forced'])
                if early==now:
                    for rep in range(2):
                        ref=data[i,rep][ARMS[now//4]]['iterations']
                        n=min(len(ref),len(opts['']))
                        assert n>=d and opts[''][:n]==ref[:n]
                print(i,d,early,now,[(z['move'],z['score_cp']) for z in opts[''][-2:]],[(m,opts[m][-1]['score_cp']) for m in t['forced']])
if __name__=='__main__':
    if len(sys.argv)>1:
        if sys.argv[1]=='check':check()
        else:worker(int(sys.argv[1]))
    else:
        freeze()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))
        check()

