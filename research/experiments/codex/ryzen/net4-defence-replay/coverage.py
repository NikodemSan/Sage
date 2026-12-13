"""Grade every check-linked sacrifice after the cheap screen missed the Vienna anchor."""

from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys

from audit import CPUS, ROOT, STOCKFISH, alternate_openings, chess, choose, configure, oracle_search, pin, position, read, sha, write


def worker(lane):
    pin(CPUS[lane])
    plan = read(ROOT/'coverage-plan.json')
    assert plan['harness_sha256']==sha(ROOT/'coverage.py') and plan['stockfish_sha256']==sha(STOCKFISH)
    cases = read(ROOT/'cases.json')['cases']
    results = []
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH), cwd=STOCKFISH.parent, timeout=120) as sf:
        configure(sf, plan)
        for case_id in plan['remaining_attack_ids'][lane::len(CPUS)]:
            case = cases[case_id]
            board = position(case)
            played_move = chess.Move.from_uci(case['played'])
            scores = {}
            for depth in plan['depths']:
                limit = chess.engine.Limit(depth=depth)
                best = oracle_search(sf, board, limit)
                played = oracle_search(sf, board, limit, played_move)
                defence = oracle_search(sf, position(case, [case['played']]), limit)
                assert all(x['depth']==depth and not x['bounded'] for x in (best, played, defence))
                scores[depth] = dict(best=best, played=played, defence=defence)
            print(case_id, case['opening'], case['san'], [(d,v['best']['cp'],v['played']['cp'],v['defence']['cp'])
                                                          for d,v in scores.items()],flush=True)
            results.append(dict(id=case_id, group='coverage', scores=scores))
    write(ROOT/'raw'/f'coverage-{lane}.json', dict(rows=results, plan_sha256=sha(ROOT/'coverage-plan.json')))


def run():
    original = read(ROOT/'plan.json')
    graded = read(ROOT/'graded.json')
    cases = read(ROOT/'cases.json')['cases']
    seen = {row['id'] for row in graded['cases']}
    missing = [c['id'] for c in cases if c['motif']['kind']=='attack' and c['id'] not in seen]
    write(ROOT/'coverage-plan.json', dict(remaining_attack_ids=missing, depths=original['depths'], cpus=CPUS,
                                          hash_mib=original['hash_mib'], threads=original['threads'],
                                          stockfish_sha256=original['stockfish_sha256'], harness_sha256=sha(ROOT/'coverage.py'),
                                          first_pass_sha256=sha(ROOT/'graded.json'), cases_sha256=sha(ROOT/'cases.json')))

    def launch(lane):
        with (ROOT/'raw'/f'coverage-{lane}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',str(ROOT/'coverage.py'),str(lane)],cwd=ROOT,stdout=log,stderr=log,
                           check=True,creationflags=subprocess.CREATE_NO_WINDOW)

    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch, range(len(CPUS))))
    new = []
    for lane in range(len(CPUS)):
        result = read(ROOT/'raw'/f'coverage-{lane}.json')
        assert result['plan_sha256']==sha(ROOT/'coverage-plan.json')
        new.extend(result['rows'])
    assert sorted(missing)==sorted(row['id'] for row in new)
    result = choose(original, cases, [*graded['cases'],*new])
    for row in result['cases']:
        assert row['id'] in range(len(cases))
    write(ROOT/'coverage.json', result)
    print(result['counts'],[(row['id'],row['classification']) for row in result['replay']],flush=True)


if __name__=='__main__':
    if len(sys.argv)==2:
        worker(int(sys.argv[1]))
    else:
        run()
