"""Freeze and scout fresh opening positions from the archived 120+0.5 self-play."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PREVIOUS = ROOT.parent/'net4-v9-reply-access'
sys.path.insert(1,str(PREVIOUS))
import scout
from scout import CPUS, STOCKFISH, chess, pin, read, sha, write

SOURCE = ROOT.parent/'net4-occupancy-vs-pin-120p05'/'evidence'


def games():
    scout.prior.MATCH = SOURCE
    return scout.prior.load_games()


def freeze():
    old = [row for a in scout.ARCHIVES for row in scout.games(a).values()]
    starts = {row['fen'] for row in old}
    families = {row['opening'] for row in old}
    fresh = sorted((g for g in games().values() if g['fen'] not in starts and g['opening'] not in families),
                   key=lambda g:g['round'])
    schedule = [[] for _ in CPUS]
    tasks = [[g['round'],arm,False] for g in fresh for arm in (g['white'],g['black'])]
    won = {g['opening'] for g in fresh if g['score'] != 0.5}
    held = set(won)
    controls = [[g['round'],g['arm'] if g['score']==1 else g['white'] if g['white']!=g['arm'] else g['black'],True]
                for g in fresh if g['score']!=0.5 and len(g['moves'])>=64]
    draws = [g for g in fresh if g['score']==0.5 and len(g['moves'])>=64]
    for side in ('white','black'):
        count=0
        for g in draws:
            if g['opening'] in held:
                continue
            controls.append([g['round'],g[side],True])
            held.add(g['opening'])
            count+=1
            if count==3:
                break
    for index, task in enumerate([*tasks,*controls]):
        schedule[index%len(CPUS)].append(task)
    assert len(fresh)==24 and len(controls)>=6
    write(ROOT/'scout-plan.json',dict(source=sha(SOURCE/'plan.json'),summary=sha(SOURCE/'SUMMARY.json'),
          hashes={Path(__file__).name:sha(Path(__file__)), 'prior_scout':sha(Path(scout.__file__))},
          prior_archives={a:sha(p/'plan.json') for a,p in scout.ARCHIVES.items()}, oracle=sha(STOCKFISH),
          cpus=CPUS,nodes=16000,depths=[20,22],max_turn=44,controls_turns=[12,24,32],
          fresh_rounds=[g['round'] for g in fresh],schedule=schedule,
          rule='Reuse the original >=70 cp loss nomination and sound controls. Scout both sides irrespective of result. Retain at most one mistake per opening.'))


def worker(lane):
    p=read(ROOT/'scout-plan.json')
    pin(CPUS[lane])
    assert sha(Path(__file__)) == p['hashes'][Path(__file__).name] and sha(Path(scout.__file__)) == p['hashes']['prior_scout']
    assert sha(SOURCE/'plan.json')==p['source'] and sha(SOURCE/'SUMMARY.json')==p['summary'] and sha(STOCKFISH)==p['oracle']
    archive=games(); results=[]
    with chess.engine.SimpleEngine.popen_uci(str(STOCKFISH),cwd=STOCKFISH.parent,timeout=120) as sf:
        sf.configure({'Threads':1,'Hash':64})
        for number,arm,control in p['schedule'][lane]:
            original=archive[number]
            score=original['score'] if original['arm']==arm else 1.-original['score']
            game={**original,'arm':arm,'score':score}
            result=scout.scout(sf,p,game,control)
            result['archive']='selfplay'
            results.append(result)
            print(number,arm,control,len(result['scored']),len(result['reviewed']),bool(result['cases']),flush=True)
    write(ROOT/'raw'/f'scout-{lane}.json',dict(plan=sha(ROOT/'scout-plan.json'),results=results))


def run():
    p=read(ROOT/'scout-plan.json')
    def launch(lane):
        with (ROOT/'raw'/f'scout-{lane}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,'worker',str(lane)],cwd=ROOT,stdout=log,
                           stderr=log,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    (ROOT/'raw').mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=len(CPUS)) as pool:
        list(pool.map(launch,range(len(CPUS))))
    all_rows=[r for lane in range(len(CPUS)) for r in read(ROOT/'raw'/f'scout-{lane}.json')['results']]
    cases=[]
    used=set()
    for game in sorted(all_rows,key=lambda x:(x['control'],x['score'],x['round'],x['arm'])):
        key=game['opening'],game['control']
        if not game['cases'] or key in used:
            continue
        used.add(key)
        case,=game['cases']
        cases.append({**{k:game[k] for k in ('round','opening','arm','score','archive','control')},**case})
    write(ROOT/'cases.json',dict(plan=sha(ROOT/'scout-plan.json'), games=len(p['fresh_rounds']),
                                 decisions=sum(len(g['scored']) for g in all_rows), cases=cases))
    print([(c['round'],c['opening'],c['arm'],c['control'],c['ply']) for c in cases],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['freeze','run','worker'])
    p.add_argument('lane',type=int,nargs='?')
    args=p.parse_args()
    if args.mode=='freeze':
        freeze()
    elif args.mode=='run':
        run()
    else:
        worker(args.lane)
