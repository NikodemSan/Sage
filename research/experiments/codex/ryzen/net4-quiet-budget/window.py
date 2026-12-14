"""Grade decisions before two-engine sustained leads, preserving the played history."""
from pathlib import Path
import sys, subprocess, collections, hashlib, json, concurrent.futures
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'net4-v9-reply-access'))
import scout
from scout import CPUS, STOCKFISH, pin, read, write, sha, chess, oracle_search
PHASE=ROOT.parent/'net4-elo-evidence-review'/'phase-results.json'
def games():
    return {k:scout.games(k) for k in scout.ARCHIVES}
def gid(r):
    return r['archive']+'-'+str(r['round'])
def group(r):
    return next((k for k,v in r['first'].items() if v<=40),'neutral')
def freeze():
    data=read(PHASE)
    tables=games()
    assert sha(STOCKFISH)==scout.prior.ORACLE_SHA
    rows=data['games']
    leads=[r for r in rows if group(r)!='neutral']
    neutral=[r for r in rows if group(r)=='neutral']
    assert len(leads)==59 and len(neutral)==133
    samples=[]
    def add(r,onset,paired):
        g=tables[r['archive']][r['round']]
        assert g['fen']==r['fen'] and g['arm']==r['arm']
        samples.append(dict(id=gid(r),group=group(r),onset=onset,paired=paired,row=r))
    # Prefer a same-opening, same-colour independent neutral game, then relax colour.
    # Use a different opening with same archive, colour and arm if necessary.
    for r in sorted(leads,key=gid):
        onset=r['first'][group(r)]-2
        def covers(n):
            g=tables[n['archive']][n['round']]
            return g['moves'][0]['ply']<2*(onset-1) and g['moves'][-1]['ply']>=2*(onset-1)
        opts=[n for n in neutral if covers(n) and n['archive']==r['archive']]
        if not opts:opts=[n for n in neutral if covers(n)]
        if opts:
            n=min(opts,key=lambda n:(n['fen']!=r['fen'],n['sage_white']!=r['sage_white'],n['arm']!=r['arm'],abs(r['round']-n['round']),gid(n)))
            add(r,onset,gid(n));add(n,onset,gid(r));neutral.remove(n)
        else:add(r,onset,None)
    tasks={}
    for s in samples:
        r=s['row'];g=tables[r['archive']][r['round']]
        b=chess.Board(g['fen'])
        s['tasks']=[]
        for m in g['moves']:
            full=m['ply']//2+1
            if full>s['onset']:break
            assert b.fen()==m['request']['fen'] and full==b.fullmove_number
            u=m['response']['move']
            if m['engine']==g['arm'] and full>=s['onset']-12 and m['response']['depth']>=8 and not m['response']['tablebase']:
                prefix=[x.uci() for x in b.move_stack]
                key=hashlib.sha256(json.dumps([g['fen'],prefix,u]).encode()).hexdigest()[:20]
                task=dict(start=g['fen'],prefix=prefix,played=u,fen=b.fen(),ply=m['ply'])
                assert tasks.setdefault(key,task)==task
                s['tasks'].append(key)
            b.push_uci(u)
    write(ROOT/'plan.json',dict(samples=samples,tasks=tasks,phase=sha(PHASE),sources=data['sources'],
        code=sha(Path(__file__)),oracle=sha(STOCKFISH),scout=sha(Path(scout.__file__)),reader=sha(Path(scout.prior.__file__)),
        cpus=CPUS,hash_mib=64,threads=1,nodes=24000,depths=[20,22],
        window='12 preceding full moves plus first agreement move, truncated at initial FEN. Only Sage decisions depth >=8.',
        rule='Per game earliest and largest 24k gap >=35 cp, best between -150 and 300. Also last eligible decision per game for controls. Grade fixed alternatives and played separately at D20 and D22. Earliest confirmed gap >=40 with best [-100,250] at both. Control abs gap <=20 both. Deduplicate identical start + prefix + played. Group by opening.',
        replay='Prioritise distinct opening mistakes from v9 leads with a common quiet D20/22 refutation, then other confirmed mistakes. Include sound controls. Replay logged search history. Isolate move-count pruning changes from LMR. Require independent recoveries and no comparable harm before any escalation.'))
    print(len(samples),len(tasks),collections.Counter(s['group'] for s in samples))
def path(stage,i):
    return ROOT/'raw'/f'{stage}-{i}.json'
def collect(stage):
    out={}
    for i in range(len(CPUS)):
        a=read(path(stage,i))
        assert a['plan']==sha(ROOT/'plan.json') and not out.keys() & a['rows'].keys()
        out.update(a['rows'])
    return out
def nominate(p,screen):
    selected={}
    for s in p['samples']:
        if not s['tasks']:continue
        good=[k for k in s['tasks'] if screen[k]['gap']>=35 and -150<=screen[k]['best']['cp']<=300]
        for k in ([good[0],max(good,key=lambda k:screen[k]['gap'])] if good else [])+[s['tasks'][-1]]:
            selected[k]=screen[k]['best']['move']
    return selected
def worker(stage,i):
    p=read(ROOT/'plan.json')
    assert sha(Path(__file__))==p['code'] and sha(STOCKFISH)==p['oracle']
    pin(CPUS[i])
    todo=p['tasks'] if stage=='screen' else read(ROOT/'selected.json')
    out={}
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for k in sorted(todo)[i::len(CPUS)]:
            task=p['tasks'][k]
            b=chess.Board(task['start'])
            for m in task['prefix']:b.push_uci(m)
            assert b.fen()==task['fen']
            u=chess.Move.from_uci(task['played'])
            def grade(limit,v=None):
                best=oracle_search(sf,b,limit,v)
                played=best if best['move']==u.uci() else oracle_search(sf,b,limit,u)
                return dict(best=best,played=played,gap=best['cp']-played['cp'])
            if stage=='screen':out[k]=grade(chess.engine.Limit(nodes=p['nodes']))
            else:
                out[k]={d:grade(chess.engine.Limit(depth=d),chess.Move.from_uci(todo[k])) for d in p['depths']}
    write(path(stage,i),dict(plan=sha(ROOT/'plan.json'),rows=out))
if __name__=='__main__':
    if len(sys.argv)>1:worker(sys.argv[1],int(sys.argv[2]))
    else:
        freeze()
        for stage in ('screen','grade'):
            with concurrent.futures.ThreadPoolExecutor(6) as ex:
                list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,stage,str(i)],check=True),range(6)))
            out=collect(stage)
            if stage=='screen':
                chosen=nominate(read(ROOT/'plan.json'),out)
                print('grading',len(chosen),flush=True)
                write(ROOT/'selected.json',chosen)
            else:assert set(out)==set(chosen)

