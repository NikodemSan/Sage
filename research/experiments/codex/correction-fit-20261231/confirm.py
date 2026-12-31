"""Untouched 6.5 and an independently compiled frozen candidate in one referee."""
import gzip
import importlib.util
import json
import multiprocessing as mp
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import build
import candidate_build
import game
from build import HERE, BOOK, CORES, BUILD, ROOT, sha

OUT = HERE/"confirm"
SEED = 6503
BASE, INC = 2000, 20
SELECTED = HERE/"chosen.json"


def schedule():
    openings = json.loads(BOOK.read_bytes())["match"]
    rng = random.Random(SEED)
    for k in range(50):
        yield [dict(i=i,fen=openings[i],base=BASE,first=rng.randrange(2))
               for i in range(12*k, 12+12*k)]


def load_module(name):
    spec = importlib.util.spec_from_file_location("candidate_"+name,BUILD/(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def init(cores, ready):
    core = cores.get()
    build.activate(core)
    sys.path.remove(str(BUILD))
    import agent, chess, zengine, zsearch
    assert Path(zsearch.__file__).parent == Path(zengine.__file__).parent == ROOT
    assert agent.WEIGHTS == build.NET and agent.TB is not None
    if core == CORES[0]:
        import check_sage65 as check
        assert check.settings_match()
        stock = json.loads((ROOT/"testing"/"sage65-fixtures.json").read_bytes())["fixtures"]
        assert json.loads(json.dumps(list(check.traces(agent)))) == stock
        print("Stock references",len(stock),flush=True)
    candidate = load_module("zsearch")
    sys.modules["zsearch"] = candidate
    try:
        driver = load_module("zengine")
    finally:
        sys.modules["zsearch"] = zsearch
    assert driver.zs is candidate and zengine.zs is zsearch
    game.core, game.agent, game.chess, game.inc = core, agent, chess, INC
    game.players = (driver.Engine(str(agent.PATH)),agent.ENGINE)
    assert all(e.tt.nbytes == 128<<20 for e in game.players)
    original = zengine.budget
    zengine.budget = lambda ms,_fixed,ply: original(ms,INC,ply)
    agent.print = lambda *args, **kwargs: None
    for e in game.players:
        agent.ENGINE = e
        e.new_game()
        board = chess.Board()
        board.push_uci(agent.get_move(board.fen(),3500))
        assert not e.last_info["fallback"]
    if core == CORES[0]:
        rows=[]
        for i,fen in enumerate(json.loads(BOOK.read_bytes())['checks']):
            timings=[None,None]
            for j in (i%2,1-i%2):
                e=game.players[j]
                e.new_game()
                e.sinfo[:]=0
                t=time.perf_counter_ns()
                m,s,d=e.search(fen,1000000,1000000,max_depth=14,allow_rescue=False)
                elapsed=time.perf_counter_ns()-t
                assert chess.Board(fen).parse_uci(m) and not e.last_info['stats']['stop']
                timings[j]=[m,int(s),int(d),int(e.sinfo[0]),elapsed]
            rows.append(timings)
        (HERE/'timing.json').write_text(json.dumps(rows,indent=1)+chr(10),newline=chr(10))
        print('Depth checks',len(rows),flush=True)
    ready.wait(timeout=300)


def pair(job):
    games = [game.play(job["fen"],w,BASE) for w in (job["first"], 1-job["first"])]
    return dict(**job,core=game.core,games=games,score=sum(g["result"] for g in games)/2)


def main():
    selected = json.loads(SELECTED.read_bytes())
    candidate_build.generate()
    OUT.mkdir(exist_ok=True)
    paths = [BOOK,ROOT/"params.json",BUILD/"zsearch.py",BUILD/"zengine.py",
             HERE/"confirm.py",HERE/"build.py",HERE/"candidate_build.py",HERE/"game.py",
             HERE/"report.py",HERE/"PLAN.md",SELECTED]
    info = dict(pin=build.PIN,net=build.NET,model=selected,seed=SEED,cores=CORES,
                clock=[BASE,INC],hashes={p.name:sha(p) for p in paths})
    path = OUT/"manifest.json"
    if path.exists():
        assert json.loads(path.read_bytes()) == info
    else:
        path.write_text(json.dumps(info,indent=2)+"\n",newline="\n")
    cores = mp.Queue()
    for cpu in CORES:
        cores.put(cpu)
    ready = mp.Barrier(len(CORES))
    start = time.monotonic()
    flags = 0
    with ProcessPoolExecutor(len(CORES),initializer=init,initargs=(cores,ready)) as pool:
        for k,jobs in enumerate(schedule()):
            path = OUT/f'b{k:02d}.json.gz'
            if path.exists():
                rows = json.loads(gzip.decompress(path.read_bytes()))
            else:
                if (HERE/'STOP').exists():
                    break
                rows = list(pool.map(pair,jobs))
                tmp = path.with_suffix('.tmp')
                tmp.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),compresslevel=4,mtime=0))
                tmp.replace(path)
                print('block',k,'games',24*(k+1),'elapsed',round(time.monotonic()-start),flush=True)
            assert len(rows)==12 and all(all(r[key]==v for key,v in job.items()) for r,job in zip(rows,jobs))
            flags += sum(g['reason']=='time' for r in rows for g in r['games'])
            if flags>8:
                raise RuntimeError("Inspect flags")
if __name__ == "__main__":
    main()
