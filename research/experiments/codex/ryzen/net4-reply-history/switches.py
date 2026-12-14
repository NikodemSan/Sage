"""Post hoc check of first-time root leaders. No playing rule."""
from reference import *
def events(its):
    return [dict(d=x['depth'],before=its[i-1]['move'],after=x['move'],prev=its[i-1]['score_cp'],now=x['score_cp']) for i,x in enumerate(its) if x['depth']>=12 and all(y['move']!=x['move'] for y in its[:i])]
def freeze():
    cases={**read(W/'cases.json'),**read(W/'extra-cases.json')}
    out={};jobs={};src={}
    def add(key,its,partial,played,case):
        ev=events(its)
        late=[r for r in ev if r['after']==its[-1]['move'] and r['d']>=len(its)-1]
        out[key]=dict(depth=len(its),partial=partial,played=played,events=ev,late=late)
        if late and played==its[-1]['move']:
            uid=key.split('-')[0]
            j=jobs.setdefault(uid,dict(moves=[],case=case))
            j['moves']=sorted(set(j['moves']+[played,late[0]['before']]))
    for k,v in cases.items():
        if k[0]!='g':continue
        its=read(W/f'raw/trace-{k}.json')['iterations']
        add(k,its,False,v['case']['played'],v['case'])
    twic=read(T/'timed-cases.json')
    for i in range(6):
        for z,phase in enumerate((i%2,3-i%2)):
            f=T/f'raw/timed-{phase}-{i}.json';src[f.name]=sha(f)
            x=read(f);assert x['arm']=='pin'
            for r in x['rows']:
                k=r['index'];add(f't{k}-{z}',r['iterations'],r['partial'],r['move'],twic[k])
    assert len(out)==316
    write(W/'switches.json',dict(script=sha(Path(__file__)),inputs=src,records=out,jobs=jobs,sf=sha(sf),design='Exploratory. Count every first-time root winner from D12 and how often final choice first wins in final two completed iterations. Compare previous incumbent with new final winner only if final played equals completed choice. Separate both pin passes in all 144 TWIC positions.'))
def work(i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<(2*i)))
    p=read(W/'switches.json')
    assert p['sf']==sha(sf)==read(W/'reference.json')['sf']
    with chess.engine.SimpleEngine.popen_uci(str(sf),cwd=sf.parent,timeout=90) as e:
        e.configure({'Threads':1,'Hash':64})
        for k in list(p['jobs'])[i::6]:
            j=p['jobs'][k];b=board(j['case'])
            scores={m:grade(e,b,m) for m in j['moves']}
            write(W/f'raw/switch-{k}.json',dict(plan=sha(W/'switches.json'),scores=scores))
            print(k,{m:[s[d]['cp'] for d in ['20','22']] for m,s in scores.items()},flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:work(int(sys.argv[1]))
    elif not (W/'switches.json').exists():freeze()
    else:
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda i:subprocess.run([sys.executable,'-B',__file__,str(i)],check=True),range(6)))

