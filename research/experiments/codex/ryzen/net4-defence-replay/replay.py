"""Use the logged Sage node budget to replay a move and its verified defence."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys

from audit import CPUS, MATCH, PRIOR, ROOT, STOCKFISH, alternate_openings, chess, configure, load_games, oracle_search, pin, position, read, sha, write

FILES = ('agent.py','sl_spec.py','weights.npz','zboard.py','zengine.py','zeval.py','zsearch.py')


def subst(text, old, new):
    assert text.count(old)==1, old
    return text.replace(old, new)


def prepare(build):
    source = MATCH.parent/'engines'/build
    dest = ROOT/'engines'/build
    dest.mkdir(parents=True,exist_ok=True)
    manifest = read(MATCH/'plan.json')['files'][build]
    for name in FILES:
        assert sha(source/name)==manifest[name]
        shutil.copy2(source/name,dest/name)
    path = dest/'zsearch.py'
    text = path.read_text(encoding='utf-8')
    text = subst(text,'SI_SIZE = 12','SI_NODE_CAP, SI_FORCE_ROOT = 12, 13\nSI_SIZE = 14')
    text = subst(text,'def check_time(sinfo, tinfo):\n','def check_time(sinfo, tinfo):\n'
                 '    if sinfo[SI_NODE_CAP] and sinfo[SI_NODES] >= sinfo[SI_NODE_CAP]:\n'
                 '        sinfo[SI_STOP] = 1\n        return\n')
    text = subst(text,'        if m == excluded:\n            continue\n',
                 '        if m == excluded or (is_root and sinfo[SI_FORCE_ROOT] and m != sinfo[SI_FORCE_ROOT]):\n'
                 '            continue\n')
    path.write_text(text,encoding='utf-8',newline='\n')
    path = dest/'zengine.py'
    text = subst(path.read_text(encoding='utf-8'),'allow_rescue: bool = True) -> tuple[str, int, int]:',
                 'allow_rescue: bool = True, node_cap: int = 0, forced: str = "") -> tuple[str, int, int]:')
    text = subst(text, '        best_move = legal[0]\n        prev_best = 0\n',
                 '        self.sinfo[zs.SI_NODE_CAP] = node_cap\n'
                 '        if forced:\n'
                 '            self.sinfo[zs.SI_FORCE_ROOT], = (m for m in legal if zb.move_to_uci(m) == forced)\n'
                 '        best_move = legal[0]\n        prev_best = 0\n')
    path.write_text(text,encoding='utf-8',newline='\n')
    return dict(source={n:manifest[n] for n in FILES}, diagnostics={n:sha(dest/n) for n in FILES})


def worker(build, plan):
    cpu = plan['build_cpus'][build]
    pin(cpu)
    package = ROOT/'engines'/build
    assert all(sha(package/name)==value for name,value in plan['packages'][build]['diagnostics'].items())
    assert plan['stockfish_sha256']==sha(STOCKFISH) and plan['harness_sha256']==sha(ROOT/'replay.py')
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    os.environ['NUMBA_CACHE_DIR'] = str(package/'numba-cache')
    # The audit runner has a local coverage.py. Only load engine and dependency modules here.
    sys.path[:] = [str(package),*(entry for entry in sys.path if Path(entry).resolve()!=ROOT)]
    import agent

    engine = agent.ENGINE
    cases = read(ROOT/'cases.json')['cases']
    coverage = read(ROOT/'coverage.json')
    grading = {row['id']:row for row in coverage['cases']}
    games = load_games()

    def search(board, perspective, cap=0, depth=64, forced=''):
        sign = 1 if perspective==board.turn else -1
        move, score, reached = engine.search(board.fen(),60_000,90_000,max_depth=depth,
                                              allow_rescue=False,node_cap=cap,forced=forced)
        info = engine.last_info
        nodes = info['stats']['nodes']
        expected_stop = bool(cap and nodes==cap)
        assert nodes<=cap or cap==0
        assert bool(info['stats']['stop'])==expected_stop
        assert move in [m.uci() for m in board.legal_moves]
        pv = agent.zsearch.find_pv(engine.bd,engine.st,engine.undo,engine.hs,engine.tt,max_len=16)
        return dict(move=move,cp=sign*score,completed=reached,info=info,pv=pv,cap=cap,requested_depth=depth)

    def setup(case, suffix=(), prime=False):
        engine.new_game()
        engine.sinfo[:]=0
        board = chess.Board(case['history_root'])
        game = games[case['round']]
        all_sage_calls = [row for row in game['moves'][:len(case['prefix'])] if row['engine']==build]
        primed = {row['ply']:row['response'] for row in all_sage_calls[-2:]} if prime else {}
        earliest = all_sage_calls[0]['ply'] if all_sage_calls else case['ply']
        prior = []
        for uci in [*case['prefix'],*suffix]:
            if board.ply() in primed and primed[board.ply()]['depth']:
                row = primed[board.ply()]
                result = search(board,board.turn,cap=row['nodes']+1,depth=row['depth'])
                prior.append(dict(ply=board.ply(),archive=row,replay=result))
            elif board.ply()>=earliest:
                engine.set_position(board.fen())
            board.push_uci(uci)
        assert board.fen()==position(case,suffix).fen()
        return board, prior

    parity = []
    for case in cases:
        if case['opening']=='vienna-gambit' and case['san']=='Bxh7+' and case['arm']==build:
            prior = read(PRIOR/'raw'/f'replay-{build}.json')['runs']['archive-prior-depth']['target']['info']['iterations']
            board,_ = setup(case,prime=True)
            check = search(board,board.turn,depth=21)
            clean = lambda rows:[{k:v for k,v in row.items() if k!='ms'} for row in rows]
            assert clean(prior)==clean(check['info']['iterations'])
            parity.append(dict(case=case['id'],depth=21,runs=clean(prior)))

    results = []
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        configure(sf,plan)
        for case_id in plan['ids']:
            case=cases[case_id]
            if case['arm']!=build:
                continue
            oracles=grading[case_id]['scores']
            defence=oracles['24']['defence']['move']
            history_suffix=(case['played'],defence)
            depth=case['search']['depth']
            cap=case['search']['nodes']
            root, prior = setup(case,prime=True)
            attacker=root.turn
            gamesearch=search(root,attacker,cap=cap)
            cold,_=setup(case)
            root_cold=search(cold,attacker,cap=cap)
            forced,_=setup(case,prime=True)
            attack=search(forced,attacker,cap=cap,forced=case['played'])
            attack_board,_=setup(case,[case['played']],prime=True)
            defender=search(attack_board,attacker,cap=cap)
            board,_=setup(case,history_suffix,prime=True)
            same_nodes=search(board,attacker,cap=cap)
            board,_=setup(case,history_suffix,prime=True)
            matched_depth=search(board,attacker,cap=cap,depth=max(1,depth-2))
            grades={}
            if board.legal_moves.count()>1 and not board.is_game_over():
                for oracle_depth in plan['depths']:
                    limit=chess.engine.Limit(depth=oracle_depth)
                    candidates={move:oracle_search(sf,board,limit,chess.Move.from_uci(move))
                                for move in {same_nodes['move'],matched_depth['move']}}
                    best_after=oracle_search(sf,board,limit)
                    assert all(x['depth']==oracle_depth and not x['bounded'] for x in [best_after,*candidates.values()])
                    grades[oracle_depth]=dict(best=best_after,sage_moves=candidates)
            result=dict(case=case_id,classification=plan['groups'][str(case_id)],defence=defence,
                        defence_agreed=defence==oracles['20']['defence']['move'],defended_fen=board.fen(),
                        prior=prior, ordinary=gamesearch, ordinary_cold=root_cold, forced_attack=attack,
                        after_attack=defender, after_defence=same_nodes, after_defence_depth=matched_depth, oracle=grades)
            results.append(result)
            print(case_id,case['opening'],case['san'],result['classification'],cap,gamesearch['move'],gamesearch['cp'],
                  attack['cp'],defender['move'],same_nodes['cp'],[value['best']['cp'] for value in grades.values()],flush=True)
    write(ROOT/'raw'/f'replay-{build}.json',dict(cpu=cpu,parity=parity,rows=results,plan_sha256=sha(ROOT/'replay-plan.json')))


def run():
    plan0=read(ROOT/'plan.json')
    cases=read(ROOT/'cases.json')['cases']
    rows=read(ROOT/'coverage.json')['cases']
    anchor, = [case['id'] for case in cases if case['opening']=='vienna-gambit' and case['san']=='Bxh7+']
    anchor_case=cases[anchor]
    known=read(PRIOR/'nomination.json')['cases'][0]
    assert known['historical']['request']['fen']==anchor_case['fen'] and known['historical']['response']['move']==anchor_case['played']
    probes=[row for row in sorted(rows,key=lambda r:r['id']) if cases[row['id']]['opening']!=anchor_case['opening']
            and cases[row['id']]['search']['score_cp']>=-100 and row['scores']['20']['played']['cp']<=-100
            and row['scores']['24']['played']['cp']<=-150 and row['scores']['24']['defence']['cp']>=125]
    controls=sorted((row for row in rows if row['classification']=='sound'),
                    key=lambda row:(not cases[row['id']]['motif']['checks'][0],row['id']))
    groups={anchor:'prior-anchor'}
    groups.update({row['id']:'downstream-probe' for row in alternate_openings(probes,cases)[:4]})
    groups.update({row['id']:'sound' for row in alternate_openings(controls,cases)[:6]})
    ids=list(groups)
    builds=sorted({cases[i]['arm'] for i in ids})
    packages={build:prepare(build) for build in builds}
    write(ROOT/'replay-plan.json',dict(ids=ids,groups=groups,packages=packages,build_cpus=dict(zip(builds,CPUS)),
                                      depths=plan0['depths'],threads=1,hash_mib=64,stockfish_sha256=plan0['stockfish_sha256'],
                                      coverage_sha256=sha(ROOT/'coverage.json'),harness_sha256=sha(ROOT/'replay.py'),
                                      selection='Include Vienna prior anchor, separate exploratory probes with archive score >= -100, '
                                                'Stockfish played <= -100 D20 and <= -150 D24 and defence >= +125 D24. '
                                                'Controls from confirmed sound moves, prefer giving check on the sacrifice.',
                                      retest='Original node cap, full history from first Sage API call, rebuilt prior two searches. '
                                             'Cold primary-root control. After defence repeat both cap alone and with archive depth minus two.'))

    def launch(build):
        with (ROOT/'raw'/f'replay-{build}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',str(ROOT/'replay.py'),build],cwd=ROOT,stdout=log,stderr=log,
                           check=True,creationflags=subprocess.CREATE_NO_WINDOW)

    with ThreadPoolExecutor(max_workers=len(builds)) as pool:
        list(pool.map(launch,builds))
    results=[]
    for build in builds:
        row=read(ROOT/'raw'/f'replay-{build}.json')
        assert row['plan_sha256']==sha(ROOT/'replay-plan.json')
        results.extend(row['rows'])
    assert sorted(row['case'] for row in results)==sorted(ids)
    write(ROOT/'replays.json',dict(plan_sha256=sha(ROOT/'replay-plan.json'),results=results))


if __name__=='__main__':
    if len(sys.argv)==2:
        worker(sys.argv[1],read(ROOT/'replay-plan.json'))
    else:
        run()
