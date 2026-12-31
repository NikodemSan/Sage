"""Recreate a small decision tree in the search loop, then run paired games."""
import gzip,json,multiprocessing as mp,random,time
from concurrent.futures import ProcessPoolExecutor
from build import BUILD,BOOK,ROOT,HERE,GATE,CORES,NET,PIN,replace,sha
from game import init,pair
TREE=HERE/'tree.json'
OUT=HERE/'games'
SEED=31122641
def emit(t):
    if 'action' in t:
        return str(t['action'])
    a,b=emit(t['yes']),emit(t['no'])
    if a==b: return a
    key={'depth':'depth','red':'red','left':'(new_depth-red)','legal':'legal',
         'history':'hscore','gap':'(alpha-static_eval)','correction':'corr_abs',
         'improving':'improving','cut':'cut_node','tt_noisy':'tt_noisy',
         'tt_pv':'tt_pv','priority':'(move_score>=SC_COUNTER)'}[t['feature']]
    return f"({a} if {key} <= {t['cut']} else {b})"
def generate():
    assert sha(TREE)=='ae54056985ab259e295c3984b220a3c330f250d02346bfc778e8ff07b9cb1591'
    assert sha(BOOK)=='b4ffd6fd83ce7356331c15c68578e5f26d62659c261375de58a6b2d9cb3d19c8'
    BUILD.mkdir(exist_ok=True)
    s=(ROOT/'zsearch.py').read_text(encoding='utf8')
    anchor='        ("rootn", np.int64, (120 * 120 if ROOTORD else 8,)),'
    s=replace(s,anchor,anchor+'\n        ("policy", np.int64, (1,)),')
    expr=emit(json.loads(TREE.read_bytes()))
    print(expr,flush=True)
    anchor='        # PVS with LMR.'
    body=f"""        if state["policy"][0] and ({GATE}):
            delta = {expr}
            red = max(0,min(new_depth - 1,red + delta))
"""
    s=replace(s,anchor,body+anchor)
    (BUILD/'zsearch.py').write_text(s, encoding='utf8',newline='\n')
    (BUILD/'params.json').write_bytes((ROOT/'params.json').read_bytes())
def main():
    generate()
    OUT.mkdir(exist_ok=True)
    record=OUT/'manifest.json'
    paths=[TREE,BOOK,BUILD/'zsearch.py',ROOT/'params.json',HERE/'build.py',HERE/'game.py',HERE/'match.py',HERE/'stock.json',HERE/'MATCH.md']
    manifest=dict(pin=PIN,net=NET,hashes={p.name:sha(p) for p in paths},cores=CORES,clock=[3000,25],seed=SEED)
    if record.exists():
        assert json.loads(record.read_bytes())==manifest
    else:
        record.write_text(json.dumps(manifest,indent=2)+'\n')
    panel=json.loads(BOOK.read_bytes())['screen']
    rng=random.Random(SEED)
    cores=mp.Queue()
    for c in CORES: cores.put(c)
    barrier=mp.Barrier(len(CORES))
    start=time.monotonic()
    flags=0
    with ProcessPoolExecutor(len(CORES),initializer=init,initargs=(cores,barrier,25)) as pool:
        for k in range(25):
            jobs=[dict(i=i,fen=panel[i]['fen'],base=3000,first=rng.randrange(2)) for i in range(12*k,12*k+12)]
            path=OUT/f'b{k:02d}.json.gz'
            if path.exists():
                rows=json.loads(gzip.decompress(path.read_bytes()))
            else:
                if (HERE/'STOP').exists():break
                rows=list(pool.map(pair,jobs))
                tmp=path.with_suffix('.tmp')
                tmp.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),compresslevel=4,mtime=0))
                tmp.replace(path)
                print('block',k,'games',24*(k+1),'elapsed',round(time.monotonic()-start),flush=True)
            assert len(rows)==12 and all(all(r[key]==val for key,val in job.items()) for r,job in zip(rows,jobs))
            flags+=sum(g['reason']=='time' for r in rows for g in r['games'])
            if flags>3: raise RuntimeError("Inspect flags")
if __name__=='__main__':
    main()
