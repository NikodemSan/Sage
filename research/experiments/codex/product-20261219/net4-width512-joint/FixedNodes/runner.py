"""SageOps lane adapter. All timed choices precede blind grading in each lane."""
import ctypes, datetime, json, math, os, subprocess, sys, time
from pathlib import Path
from setup_stage import ARMS, ROOT, ENG, OUT, CPUS, SF, sha, read, validate
import chess
import chess.engine

def pin(cpu):
    kernel=ctypes.WinDLL('kernel32')
    assert kernel.SetProcessAffinityMask(ctypes.c_void_p(-1),ctypes.c_size_t(1<<cpu))

def cases(cpu):
    return read(ROOT/'sample.json')['cases'][CPUS.index(cpu)::len(CPUS)]

def boards(case):
    b=chess.Board()
    start=0
    for i,pick in enumerate(case['picks']):
        for u in case['history'][start:pick['ply']]: b.push_uci(u)
        start=pick['ply']
        assert b.ply()==start and b.fen()==pick['fen']
        assert sorted(pick['order'])==list('ABC')
        assert not b.is_game_over() and not b.is_repetition(3) and not b.is_fifty_moves()
        assert b.legal_moves.count()>1 and len(b.piece_map())>=9
        yield f"{case['id']}-{i}",pick,b.copy()

def grade(engine,b,u,nodes):
    trace=[]
    with engine.analysis(b,chess.engine.Limit(nodes=nodes),game=object(),root_moves=[b.parse_uci(u)]) as analysis:
        for row in analysis:
            if not row.get('pv') or 'score' not in row or 'wdl' not in row:continue
            if row.get('upperbound') or row.get('lowerbound'):continue
            pv=[m.uci() for m in row['pv'][:10]]
            assert pv[0]==u
            trace.append(dict(cp=row['score'].pov(b.turn).score(mate_score=10000),
                wdl=list(row['wdl'].pov(b.turn)),pv=pv,depth=row['depth'],nodes=row['nodes']))
    assert trace
    return trace

def make_engines(cpu):
    os.environ['NUMBA_CACHE_DIR']=str(ROOT/'cache'/str(cpu))
    sys.path.insert(0,str(ENG))
    import zengine, zeval
    assert zeval.KING_REGION.tolist()==[2*(i//16)+i%8//4 for i in range(64)]
    models={a:zengine.Engine(str(ENG/(a+'.npz'))) for a in ARMS}
    for a,e in models.items():
        assert e.mode==1 and e.w1.shape==(6145,256 if a=='A' else 512)
        if a=='C':
            assert e.w2.size>8200 and e.w2[8200]==3 and e.w2[8203]==0
        else:
            assert e.w2.size==8*(2*e.w1.shape[1]+1)
        assert e.tt.nbytes==128*1024**2
        e.search(chess.STARTING_FEN,30000,30000,max_depth=5,allow_rescue=False)
        e.new_game()
        e.search(chess.STARTING_FEN,1e9,120000,allow_rescue=False,node_cap=16384)
        assert e.last_info['stats']['nodes']==16384 and e.last_info['stats']['stop']==1
    return models

def search(models,b,order,ms,reference):
    import zboard as zb
    # Reconstruct the hash list through the preceding ply. Engine.search adds this root.
    bd,st,_,_=zb.new_state()
    board=chess.Board()
    history=[]
    for m in b.move_stack:
        zb.set_fen(bd,st,board.fen())
        history.append(int(zb.compute_hash(bd,st)))
        board.push(m)
    fen=b.fen()
    assert board.fen()==fen
    choices={}
    for a in order:
        if a=="A":continue
        e=models[a]
        e.new_game()
        e.sinfo[:]=0
        e.game_hashes=history.copy()
        start=time.perf_counter_ns()
        move,cp,depth=e.search(fen,1e9,ms,allow_rescue=False,node_cap=reference['cap'])
        elapsed=time.perf_counter_ns()-start
        assert b.parse_uci(move) and not e.last_info['fallback']
        assert e.game_hashes[:-1]==history
        choices[a]=dict(move=move,cp=cp,depth=depth,ns=elapsed,info=e.last_info)
    assert models['B'].game_hashes==models['C'].game_hashes
    choices['T']=reference['timed']
    check_budget(choices,reference)
    return choices

def check_budget(choices,reference):
    assert choices['T']==reference['timed']
    for a in ARMS:
        choice=choices[a]
        info=choice['info']
        stats=info['stats']
        if stats['stop']:
            assert stats['nodes']==reference['cap'],(stats,reference['cap'])
        else:
            assert stats['nodes']<reference['cap'] and abs(choice['cp'])>29000 and choice['depth']>=4
    # Reproduce the archived conventional search down to every completed iteration.
    def signature(x):
        info=x['info']
        return (x['move'],x['cp'],x['depth'],info['stats'],info['partial_iteration_used'],
                [(v['depth'],v['move'],v['score_cp'],v['nodes']) for v in info['iterations']])
    assert signature(choices['B'])==signature(reference['control']),reference['fen']

def emit(handle,**row):
    print(json.dumps(row,allow_nan=False),file=handle,flush=True)

def run(cpu,plan):
    pin(cpu)
    lane=OUT/f'cpu{cpu}'
    lane.mkdir()
    assert ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    references=read(ROOT/'reference.json')
    print('Loading two models',flush=True)
    players=make_engines(cpu)
    todo=[]
    with (lane/'search.jsonl').open('x') as stream:
        emit(stream,plan=sha(OUT/'plan.json'),cpu=cpu,utc=datetime.datetime.now(datetime.UTC).isoformat())
        for case in cases(cpu):
            for key,pick,b in boards(case):
                reference=references[key]
                assert reference['fen']==b.fen()
                choices=search(players,b,pick['order'],plan['watchdog_ms'],reference)
                emit(stream,key=key,fen=b.fen(),cap=reference['cap'],choices=choices)
                moves=sorted({row['move'] for row in choices.values()})
                if len(moves)>1:todo.append((key,b,moves))
            print('Finished game sample',case['id'],flush=True)
    del players
    print('Grading',len(todo),'disagreements',flush=True)
    with (lane/'grades.jsonl').open('x') as stream:
        with chess.engine.SimpleEngine.popen_uci(str(SF),creationflags=subprocess.CREATE_NO_WINDOW) as sf:
            k=ctypes.WinDLL('kernel32')
            k.OpenProcess.restype=ctypes.c_void_p
            h=ctypes.c_void_p(k.OpenProcess(0x200,False,sf.transport.get_pid()))
            try:assert h.value and k.SetProcessAffinityMask(h,ctypes.c_size_t(1<<cpu))
            finally:k.CloseHandle(h)
            sf.configure({'Threads':1,'Hash':32,'UCI_ShowWDL':True})
            for key,b,moves in todo:
                lines={u:grade(sf,b,u,plan['judge_nodes']) for u in moves}
                emit(stream,key=key,lines=lines)
    print('Lane done',flush=True)

def verify(cpu,plan,out=OUT):
    lane=out/f'cpu{cpu}'
    def rows(name):
        return iter(map(json.loads,(lane/name).read_text().splitlines()))
    searches=rows('search.jsonl')
    grades=rows('grades.jsonl')
    header=next(searches)
    assert header['cpu']==cpu and header['plan']==sha(out/'plan.json')
    references=read(ROOT/'reference.json')
    flat=[]
    for case in cases(cpu):
        for key,pick,b in boards(case):
            entry=next(searches)
            assert entry['key']==key and entry['fen']==b.fen()
            choices=entry['choices']
            reference=references[key]
            assert reference['fen']==b.fen() and entry['cap']==reference['cap']
            assert ''.join(choices)==pick['order'].replace('A','')+'T'
            check_budget(choices,reference)
            for a,row in choices.items():
                info=row['info']
                assert b.parse_uci(row['move']) and info['score_cp']==row['cp']
                assert not info['forced_move'] and not info['fallback'] and not info['anti_repeat']['triggered']
                assert len(info['iterations'])==info['depth']==row['depth']>0
                assert info['stats']['nodes']>0 and row['ns']>0 and math.isfinite(row['ns'])
                for d,it in enumerate(info['iterations'],1):
                    assert it['depth']==d and b.parse_uci(it['move']) and it['nodes']<=info['stats']['nodes']
                if not info['partial_iteration_used']:assert info['iterations'][-1]['move']==row['move']
            moves=sorted({row['move'] for row in choices.values()})
            lines={}
            if len(moves)>1:
                record=next(grades)
                assert record['key']==key and list(record['lines'])==moves
                lines=record['lines']
                for u,trace in lines.items():
                    assert trace
                    for v in trace:
                        assert v['pv'][0]==u and v['depth']>0 and v['nodes']>0
                        assert sum(v['wdl'])==1000 and min(v['wdl'])>=0 and isinstance(v['cp'],int)
                        test=b.copy(stack=False)
                        for move in v['pv']:test.push_uci(move)
            flat.append(dict(id=case['id'],eco=case['eco'],key=key,cpu=cpu,ply=b.ply(),fen=b.fen(),
                             order=pick['order'].replace('A',''),cap=reference['cap'],pieces=len(b.piece_map()),choices=choices,
                             grades={u:trace[-1] for u,trace in lines.items()}))
    assert next(searches,None) is None and next(grades,None) is None
    assert len(flat)==plan['positions']//len(CPUS)
    result=dict(cpu=cpu,positions=len(flat),graded=sum(bool(x['grades']) for x in flat),
                hashes={f:sha(lane/f) for f in ('search.jsonl','grades.jsonl')},plan=header['plan'])
    return result,flat

def main():
    plan=validate()
    action=sys.argv[1]
    if action=='summary':
        assert Path(sys.argv[2]).resolve()==OUT
        from report import summarize
        print(json.dumps(summarize(plan),allow_nan=False))
        return
    assert Path(sys.argv[2]).resolve()==ENG and Path(sys.argv[3]).resolve()==OUT
    cpu=int(sys.argv[4])
    assert cpu in CPUS
    if action=='run':run(cpu,plan)
    elif action=='verify':print(json.dumps(verify(cpu,plan)[0]))
    else:raise ValueError(action)

if __name__=='__main__':main()
