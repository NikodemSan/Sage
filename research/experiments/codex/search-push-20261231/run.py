"""Pair complementary subsets of changes, reversing colours for each opening."""
import gzip, json, random, time, multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from build import PIN, NET, HERE, BOOK, ROOT, BUILD, CORES, sha
from changes import NAMES, generate
from game import init, pair
SEED = 1231065
OUT = HERE/'screen'
BLOCKS = 16
BASE, INC = 1400, 12


def schedule():
    rng = random.Random(SEED)
    positions = json.loads(BOOK.read_bytes())['tune']
    for k in range(BLOCKS):
        jobs = []
        for _ in range(3):
            # A Hadamard design with independent sign flips in every 16-pair batch.
            columns = rng.sample(range(1,16),15)
            signs = rng.randrange(32768)
            for row in rng.sample(range(16),16):
                bits = sum(((row & c).bit_count() & 1) << j for j,c in enumerate(columns)) ^ signs
                i = 48*k+len(jobs)
                jobs.append(dict(i=i,fen=positions[i]['fen'],base=BASE,
                                 first=rng.randrange(2),masks=[2*bits+1,65535-2*bits]))
        yield jobs


def run():
    generate()
    OUT.mkdir(exist_ok=True)
    paths = [BOOK, ROOT/'params.json', BUILD/'zsearch.py', BUILD/'zengine.py',
             HERE/'build.py', HERE/'changes.py', HERE/'game.py', HERE/'run.py', HERE/'PLAN.md']
    info = dict(pin=PIN,net=NET,cores=CORES,clock=[BASE,INC],seed=SEED,columns=NAMES,
                hashes={p.name:sha(p) for p in paths})
    manifest = OUT/'manifest.json'
    if manifest.exists():
        assert json.loads(manifest.read_bytes()) == info
    else:
        manifest.write_text(json.dumps(info,indent=2)+'\n',newline='\n')
    cores = mp.Queue()
    for c in CORES:
        cores.put(c)
    ready = mp.Barrier(len(CORES))
    flags = 0
    start = time.monotonic()
    with ProcessPoolExecutor(len(CORES),initializer=init,initargs=(cores,ready,INC)) as pool:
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
                print('block',k,'games',96*(k+1),'elapsed',round(time.monotonic()-start),flush=True)
            assert len(rows)==48 and all(all(r[key]==v for key,v in job.items()) for r,job in zip(rows,jobs))
            flags += sum(g['reason']=='time' for r in rows for g in r['games'])
            if flags>6:
                raise RuntimeError("Inspect flags")
if __name__ == "__main__":
    run()
