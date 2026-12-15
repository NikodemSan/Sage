"""Verify the original event stream, export paired decisions, and grade moves without arm labels."""
from run import cpus,sha,cf,Path,subprocess,ctypes,json,os,chess
import chess.engine,random,sys,hashlib
sf=Path(os.environ.get('SF18','../net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe')).resolve()
def save(name,data):
    if Path(name).exists():
        assert json.load(open(name))==data,name
    else:
        with open(name,'x') as f:json.dump(data,f,indent=1)
def check():
    plan=json.load(open('plan.json'))
    for p,h in plan['files'].items():assert sha(p)==h
    assert sha('plan.json')=='5b854352f65674aa871acf8ce273b44f6cffbae666efa6a426badcbd28eed951'
    games=json.load(open('starts.json'))
    assert len(games)==len({g['eco'] for g in games})==len({g['fen'] for g in games})==36
    records=[];ends=[];hashes={};over=[]
    for cpu in cpus:
        f=f'lane{cpu}.jsonl'
        hashes[f]=sha(f)
        rows=iter(map(json.loads,open(f)))
        ready=next(rows)
        assert ready['type']=='ready' and ready['cpu']==cpu and ready['plan']==sha('plan.json')
        for g in games[cpu//2::6]:
            start=chess.Board()
            for m in g['moves']:start.push_uci(m)
            assert start.fen()==g['fen'] and start.ply()==16
            b=chess.Board(g['fen'])
            moves=[];replies=[None,None]
            assert len(g['schedule'])==20
            for p in range(16,64):
                if b.is_game_over() or b.is_repetition(3) or b.is_fifty_moves():break
                r=next(rows);k=p%2
                assert r['type']=='move' and (r['id'],r['p'],r['fen'])==(g['id'],p,b.fen())
                assert r['expected']==replies[k] and r['predicted']==bool(moves and moves[-1]==replies[k])
                order=g['schedule'].get(str(p),'W')
                assert r['order']==order==''.join(r['results'])
                for a,q in r['results'].items():
                    assert q['u']==q['pv'][0] and b.parse_uci(q['u'])
                    assert q['info']['forced_move']==(b.legal_moves.count()==1)
                    assert not q['info']['fallback'] and q['reset']<1500
                    if q['ms']>3000:over.append([cpu,r['id'],p,a,q['ms'],order])
                    h=q['info']['iterations']
                    assert all(x['depth']==j+1 and b.parse_uci(x['move']) for j,x in enumerate(h))
                if len(order)==2:
                    choices={a:q['u'] for a,q in r['results'].items()}
                    records.append(dict(id=g['id'],p=p,key=str(g['id'])+'-'+str(p),fen=b.fen(),start=g['fen'],history=moves.copy(),choices=choices,ttdepth=r['ttdepth'],predicted=r['predicted'],order=order,forced=b.legal_moves.count()==1,men=len(b.piece_map()),details={a:dict(ms=q['ms'],reset=q['reset'],score=q['s'],nodes=q['info']['stats']['nodes'],partial=q['info'].get('partial_iteration_used',False),depth=q['info']['depth']) for a,q in r['results'].items()}))
                w=r['results']['W'];replies[k]=w['pv'][1] if len(w['pv'])>1 else None
                moves.append(w['u']);b.push_uci(w['u'])
            end=next(rows)
            assert (end['type'],end['id'],end['plies'],end['end'])==('end',g['id'],len(moves),b.fen())
            ends.append(dict(id=g['id'],plies=len(moves),end=b.fen()))
        assert next(rows)==dict(type='done',cpu=cpu) and next(rows,None) is None
    records.sort(key=lambda r:(r['id'],r['p']))
    jobs=[]
    for x in records:
        choices=sorted(set(x['choices'].values()))
        if len(choices)==1:continue
        jobs.append({k:x[k] for k in ('key','start','history','fen')}|dict(moves=choices))
    random.Random(15122241).shuffle(jobs)
    save('decisions.json',records);save('blind.json',jobs)
    save('audit.json',dict(streams=hashes,ends=ends,over3000=over,paired=len(records),diff=len(jobs),hashes={p:sha(p) for p in ('plan.json','decisions.json','blind.json','interruption.json')}))
    print('audit',len(records),len(jobs),'differences',len(over),'long time readings',flush=True)
def engine(cpu):
    e=chess.engine.SimpleEngine.popen_uci(str(sf),creationflags=subprocess.CREATE_NO_WINDOW)
    k=ctypes.WinDLL('kernel32');k.OpenProcess.restype=ctypes.c_void_p
    h=ctypes.c_void_p(k.OpenProcess(0x200,False,e.transport.get_pid()))
    assert k.SetProcessAffinityMask(h,ctypes.c_size_t(1<<cpu))
    k.CloseHandle(h)
    e.configure({'Threads':1,'Hash':32,'UCI_ShowWDL':True})
    return e
def probe(e,b,u,n):
    out=[]
    with e.analysis(b,chess.engine.Limit(nodes=n),game=object(),root_moves=[b.parse_uci(u)]) as stream:
        for i in stream:
            if not (i.get('pv') and 'score' in i and 'wdl' in i) or i.get('lowerbound') or i.get('upperbound'):continue
            assert i['pv'][0].uci()==u
            v=i['wdl'].pov(b.turn)
            out.append(dict(cp=i['score'].pov(b.turn).score(mate_score=10000),wdl=list(v),pv=[m.uci() for m in i['pv'][:10]],d=i['depth'],nodes=i['nodes']))
    assert out and any(x['nodes']<=160000 for x in out)
    return out
def grade(cpu):
    jobs=json.load(open('blind.json'))[cpu//2::6]
    e=engine(cpu)
    try:
        file=Path(f'sf{cpu}.jsonl')
        done=list(map(json.loads,file.open())) if file.exists() else []
        assert [d['key'] for d in done]==[t['key'] for t in jobs[:len(done)]]
        with open(file,'a') as f:
            for j in jobs[len(done):]:
                b=chess.Board(j['start'])
                for u in j['history']:b.push_uci(u)
                assert b.fen()==j['fen']
                lines={u:probe(e,b,u,800000) for u in j['moves']}
                a,d=[v[-1]['cp'] for v in lines.values()]
                deep={u:probe(e,b,u,3200000) for u in j['moves']} if abs(a-d)>=40 else {}
                print(json.dumps(dict(key=j['key'],lines=lines,deep=deep)),file=f,flush=True)
    finally:e.quit()
if __name__=='__main__':
    check()
    if 'check' not in sys.argv:
        assert sha(sf)=='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
        save('grading.json',dict(blind=sha('blind.json'),sf=sha(sf),script=sha('grade.py')))
        with cf.ThreadPoolExecutor(6) as pool:list(pool.map(grade,cpus))
        print('complete')
