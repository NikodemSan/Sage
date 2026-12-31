"""Reproducible blocks of randomised full-depth checks on late quiet moves."""
from build import HERE, BOOK, ROOT, BUILD, CORES, NET, PIN, activate, generate, sha, verify
from concurrent.futures import ProcessPoolExecutor
import json, multiprocessing as mp, time
OUT = HERE / 'data'
def init(cores, event):
    global e, np
    core = cores.get()
    activate(core)
    import agent, numpy as np
    e = agent.ENGINE
    if core == CORES[0]:
        verify(agent)
        event.set()
    if not event.wait(150):
        raise RuntimeError("No verification")
    assert agent.WEIGHTS == NET

def one(job):
    i, fen = job
    e.new_game()
    e.sinfo[:] = 0
    e.last_fen = ""
    p = e._storage["probe"]
    p[:] = (1, 0, 17291 + 8191*i, 0)
    m, cp, dep = e.search(fen, 1000000, 1000000, max_depth=14, allow_rescue=False)
    n = int(p[3])
    assert not p[1] and not e.last_info['stats']['stop'] and n <= 65536, (i, p)
    rows = e._storage["samples"][:n].copy()
    # Repetition, cycle bounds and dead material can exit before SI_NODES increments.
    assert (rows[:,[11,13]] >= 0).all() and (rows[rows[:,9] == 0,11] == 0).all()
    assert (rows[(rows[:,9]>0)&(rows[:,11]==0),13] == 0).all()
    return [i, m, int(cp), int(dep), int(e.sinfo[0]), n], rows

def main():
    generate()
    assert sha(BOOK) == "b4ffd6fd83ce7356331c15c68578e5f26d62659c261375de58a6b2d9cb3d19c8"
    panel = json.loads(BOOK.read_bytes())
    def keys(part):
        return {' '.join(r['fen'].split()[:4]) for r in panel[part]}
    assert not keys('tune') & (keys('screen') | keys('confirm'))
    OUT.mkdir(exist_ok=True)
    paths = [BOOK, HERE/"stock.json", HERE/'build.py', HERE/'collect.py', BUILD/'zsearch.py', ROOT/'zengine.py', ROOT/'params.json']
    manifest = dict(pin=PIN, net=NET, hashes={p.name:sha(p) for p in paths}, cores=CORES, depth=14,
                    fields="depth stock_red order history alpha_minus_static abs_correction flags high_priority arm red reduced_gap reduced_nodes full_gap full_nodes ply move".split())
    record = OUT/'manifest.json'
    if record.exists() and any(OUT.glob('b*.npz')):
        assert json.loads(record.read_text()) == manifest
    else:
        record.write_text(json.dumps(manifest, indent=2)+'\n')
    import numpy as np
    cores = mp.Queue()
    for cpu in CORES:
        cores.put(cpu)
    t = time.monotonic()
    with ProcessPoolExecutor(len(CORES), initializer=init, initargs=(cores,mp.Event())) as pool:
        for block in range(40):
            path = OUT/f'b{block:02d}.npz'
            if path.exists():
                continue
            if (HERE/'STOP').exists():
                break
            results = list(pool.map(one, [(i, panel['tune'][i]['fen']) for i in range(30*block,30*block+30)]))
            headers, data = zip(*results)
            rows = np.concatenate(data)
            tmp = path.with_suffix('.tmp')
            with tmp.open('wb') as f:
                np.savez_compressed(f, headers=np.array(headers), rows=rows)
            tmp.replace(path)
            print(block, int(time.monotonic()-t), 's', sum(x[4] for x in headers), 'nodes',len(rows),'checks', int(((rows[:,9]>0)&(rows[:,10]<=0)&(rows[:,12]>0)).sum()), 'misses',flush=True)
if __name__ == '__main__':
    main()
