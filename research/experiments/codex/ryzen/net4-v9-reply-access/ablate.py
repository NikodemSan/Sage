"""Distinguish full-depth access at the original move rank from promotion to first."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys

from full_history import run_case
from replay_replies import AUDIT, CPUS, ROOT
from scout import games, pin, read, sha, write


def worker(index, lane):
    plan = read(ROOT/'ablation-plan.json')
    assert plan['harness'] == sha(Path(__file__))
    cases = read(ROOT/'cases.json')['cases']
    case = cases[index]
    pin(CPUS[lane])
    package = ROOT/'ablation-engines'/case['arm']
    for name,digest in plan['packages'][case['arm']].items():
        assert sha(package/name)==digest
    for key in tuple(os.environ):
        if key.upper().startswith('SAGE_'):
            del os.environ[key]
    os.environ['NUMBA_CACHE_DIR']=str(package/f'numba-cache-{lane}')
    helpers = (AUDIT, ROOT.parent/'net4-v9-search-loss-audit')
    sys.path[:] = [str(package), *(entry for entry in sys.path if Path(entry).resolve() not in helpers)]
    full = read(ROOT/'full-plan.json')
    assert plan['full_plan'] == sha(ROOT/'full-plan.json') and full['harness'] == sha(Path(ROOT/'full_history.py'))
    row = run_case(index,case,games(case['archive'])[case['round']],full)
    assert row['archive_exact']
    write(ROOT/'raw'/f'ablation-{index}.json',dict(plan=sha(ROOT/'ablation-plan.json'),row=row))
    print(index, row['ordinary']['move'], row['analyses']['priority']['move'], flush=True)


def run():
    manifest = read(ROOT/'replay-plan.json')['packages']
    cases = read(ROOT/'cases.json')['cases']
    indexes = [0,1,5]
    packages = {}
    for build in sorted({cases[i]['arm'] for i in indexes}):
        source, target = ROOT/'engines'/build, ROOT/'ablation-engines'/build
        target.mkdir(parents=True)
        for name, digest in manifest[build]['diagnostics'].items():
            assert sha(source/name)==digest
            shutil.copyfile(source/name,target/name)
        path = target/'zsearch.py'
        code = path.read_text(encoding='utf-8')
        start = code.index('        if sinfo[SI_W_PROMOTE]:')
        end = code.index('\n    best = -INF',start)
        code = code[:start]+code[end:]
        anchor = '        # PVS with LMR. Stage 0:'
        assert code.count(anchor)==1
        code=code.replace(anchor, '        if watch_move and sinfo[SI_W_PROMOTE]:\n            red = 0\n'+anchor)
        path.write_text(code,encoding='utf-8',newline='\n')
        packages[build] = {name:sha(target/name) for name in manifest[build]['diagnostics']}
    path = ROOT/'ablation-plan.json'
    write(path,dict(harness=sha(Path(__file__)),full_plan=sha(ROOT/'full-plan.json'),packages=packages,
                    indexes=indexes,selection='Two promotion positives plus the exact Taimanov loss with ordinary full-depth reply access.'))
    def launch(job):
        lane,index=job
        with (ROOT/'raw'/f'ablation-{index}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,'worker',str(index),str(lane)],cwd=ROOT,
                           stdout=log,stderr=log,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=len(indexes)) as pool:
        list(pool.map(launch,enumerate(indexes)))
    outputs = [read(ROOT/'raw'/f'ablation-{i}.json') for i in indexes]
    assert all(out['plan']==sha(path) for out in outputs)
    write(ROOT/'ablation.json',dict(plan=sha(path),results=outputs))


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['run','worker'])
    p.add_argument('index',type=int,nargs='?')
    p.add_argument('lane',type=int,nargs='?')
    args=p.parse_args()
    if args.mode=='run':
        run()
    else:
        worker(args.index,args.lane)
