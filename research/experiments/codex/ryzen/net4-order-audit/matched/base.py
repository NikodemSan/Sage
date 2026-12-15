"""Produce clean independent builds from the previously pinned Net 4 archive."""
from pathlib import Path
import json,hashlib,sys,difflib,os,subprocess,ctypes,time,concurrent.futures
R=Path(__file__).resolve().parent
T=R.parent/'net4-quiet-time'
H=R.parent/'net4-reply-history'
ARMS=['pin','near','first']
CPUS=[0,2,4,6,8,10]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,x):
    with p.open('x',encoding='utf8',newline='') as f:json.dump(x,f,indent=1);f.write('\n')
def pin(i):
    assert ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<CPUS[i]))
def edit(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)
def patch(t,arm):
    t=edit(t,'SI_SIZE = 12','''SI_PREV_ROOT, SI_REPLY, SI_CURRENT_ROOT, SI_CHILD_REPLY, SI_NEW_REPLY = range(12, 17)
SI_SIZE = 17''')
    a,b=t.split('def negamax(')
    b=edit(b,'    best = -INF\n    best_move = 0','''    reply_node = ply == 1 and excluded == 0
    if reply_node and sinfo[SI_REPLY] and sinfo[SI_CURRENT_ROOT] == sinfo[SI_PREV_ROOT]:
        for ri in range(n):
            if mv[ri] == sinfo[SI_REPLY]:
                sc[ri] = SC_TT + 1
                break
    scout_move = 0
    scout_score = -INF
    first_reply = 0
    second_reply = 0
    best = -INF
    best_move = 0''')
    b=edit(b,'            score = -negamax(','''            if is_root:
                sinfo[SI_CURRENT_ROOT] = m
                sinfo[SI_CHILD_REPLY] = 0
            score = -negamax(''')
    b=edit(b,'            if sinfo[SI_STOP] or score <= alpha:', '''            if reply_node:
                if legal == 1:
                    first_reply = m
                elif legal == 2:
                    second_reply = m
                # In the accepted PV a failed scout cannot be the winning reply.
                # Strict comparison retains the earliest search rank on ties.
                if stage == 1 and score <= alpha and score > scout_score:
                    scout_move = m
                    scout_score = score
            if sinfo[SI_STOP] or score <= alpha:''')
    b=edit(b,'                    sinfo[SI_ROOT_BEST] = m','''                    sinfo[SI_NEW_REPLY] = sinfo[SI_CHILD_REPLY]
                    sinfo[SI_ROOT_BEST] = m''')
    pick='scout_move' if arm=='near' else 'first_reply if first_reply != best_move else second_reply'
    b=edit(b,'    return best\n',f'''    if reply_node and best_move and scout_move and 0 <= best - scout_score <= 10:
        sinfo[SI_CHILD_REPLY] = {pick}
    return best
''')
    return a+'def negamax('+b
def build():
    planned=read(T/'plan.json')
    assert planned['source']=='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
    assert planned['net']=='e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6'
    packages={}
    for arm in ARMS:
        dest=R/'engines'/arm;dest.mkdir(parents=True)
        diff=[];files={}
        for n,h in planned['engines']['pin'].items():
            path=T/'engines'/'pin'/n
            assert sha(path)==h
            data=path.read_bytes()
            if arm!='pin' and n in ['zengine.py','zsearch.py']:
                src=path.read_text(encoding='utf8')
                if n=='zsearch.py':s=patch(src,arm)
                else:s=edit(src,'            prev_score = int(score)','''            # Only commit a response after an accepted aspiration search.
            self.sinfo[zs.SI_PREV_ROOT] = rb
            self.sinfo[zs.SI_REPLY] = self.sinfo[zs.SI_NEW_REPLY] if depth >= 11 and rb else 0
            prev_score = int(score)''')
                diff+=list(difflib.unified_diff(src.splitlines(True),s.splitlines(True),'a/'+n,'b/'+n))
                data=s.encode()
            if n.endswith('.py'):compile(data,n,'exec')
            (dest/n).open('xb').write(data)
            files[n]=sha(dest/n)
        if diff:(R/(arm+'.patch')).open('xb').write(''.join(diff).encode())
        packages[arm]=files
    save(R/'build.json',dict(source=planned['source'],net=planned['net'],script=sha(Path(__file__)),engines=packages))
def start(arm):
    for k in list(os.environ):
        if k.upper().startswith('SAGE_'):del os.environ[k]
    path=R/'engines'/arm
    assert not (path/'params.json').exists()
    assert all(sha(path/f)==v for f,v in read(R/'build.json')['engines'][arm].items())
    sys.path.insert(0,str(path))
    os.environ.update(NUMBA_CACHE_DIR=str(R/'cache'/arm),SAGE_NUMBA_CACHE='1',NUMBA_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    begin=time.perf_counter()
    import agent
    return agent.ENGINE,time.perf_counter()-begin
def prime(e,c):
    e.new_game();e.sinfo[:]=0;e.last_move=0
    out=[]
    for j,f in enumerate(c['prefix']):
        if f.split()[1]==c['fen'].split()[1] and len(c['prefix'])-j<=6:
            m,s,d=e.search(f,60000,60000,max_depth=8,allow_rescue=False)
            assert not e.last_info['stats']['stop']
            out.append([m,s,d,e.last_info['stats']['nodes']])
        else:e.set_position(f)
    assert len(out)==3
    return out
def check(arm):
    pin(ARMS.index(arm))
    e,load=start(arm)
    history=read(H/'cases.json')
    rows={}
    for k,c in history.items():
        if not k.startswith('t'):continue
        a=read(H/f'raw/live-{k}.json')['results']
        r=a['base' if arm=='pin' or a[arm].get('inactive') else arm]
        ctrl=min(17,r['depth'])
        jobs=prime(e,c['case'])
        assert jobs==read(H/f'raw/trace-{k}.json')['prime']
        m,s,d=e.search(c['case']['fen'],60000,90000,max_depth=ctrl,allow_rescue=False)
        expect=[{q:z[q] for q in ('move','depth','score_cp','nodes')} for z in r['calls'][:ctrl]]
        got=[{q:z[q] for q in expect[0]} for z in e.last_info['iterations']]
        assert expect==got and d==ctrl and m==expect[-1]['move'] and s==expect[-1]['score_cp'] and not e.last_info['stats']['stop'],(k,got[-1],expect[-1])
        rows[k]=dict(prime=jobs,iterations=got,prior=sha(H/f'raw/live-{k}.json'))
    assert len(rows)==34
    save(R/f'check-{arm}.json',dict(build=sha(R/'build.json'),arm=arm,load=load,rows=rows))
    print(arm,len(rows),load,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:check(sys.argv[1])
    else:
        build()
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda a:subprocess.run([sys.executable,'-B',__file__,a],check=True),ARMS))

