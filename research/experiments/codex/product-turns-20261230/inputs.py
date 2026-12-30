"""Read the two completed compact archives and prepare private instruments for fixed-node diagnosis."""
from pathlib import Path
import ast,datetime,gzip,hashlib,json,sys
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):
    __import__('os').environ[key]='1'
R=Path(__file__).resolve().parent
D=R.parent
ARCHIVE=D/'sage-public-research/research/experiments/codex'
if (D/'product-runtime-games-20261229').is_dir():ARCHIVE=D
SRC=D/'net4-product-runtime/staging/cold-trial-12'
TARGET=R/'replay-engine'
RAW=R/'raw'
SF=D/'net4-search-scaling-inputs/stockfish/stockfish-windows-x86-64-avx2.exe'
JUDGE='c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'
WEIGHT='b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2'
CPU=(4,6,8,10)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(p):return json.loads(p.read_bytes())
def store(p,data):
    if p.exists():assert p.read_bytes()==data,p
    else:
        with p.open('xb') as f:f.write(data)
def save(p,x):store(p,(json.dumps(x,sort_keys=True,allow_nan=False,indent=2)+'\n').encode())
def load(p):
    with gzip.open(p,'rb') as f:return json.load(f)
def archive():
    import chess
    sources=read(R/'sources.json')['files']
    def blob(n):
        b=(ARCHIVE/n).read_bytes()
        # Binary and text attributes in the source folders preserve their original bytes.
        assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==sources[n],n
        return b
    files=None
    timelines={}
    for group,side in [('runtime','trial'),('policy','control')]:
        rel='product-'+group+'-games-20261229/'
        plan=json.loads(blob(rel+'match/evidence/plan.json'))
        score=json.loads(blob(rel+'match-scores.json'))
        result=json.loads(blob(rel+'match-result.json'))
        grade=json.loads(blob(rel+'opening-audit.json'))
        assert len([x for x in grade['audit'] if x['selected']])==180
        assert result['points']==sum(x['score'] for x in score['rounds'])
        player=plan['files'][side]
        assert player['weights.npz']==WEIGHT and len(player)==78 and files in (None,player)
        files=player
        for cpu in plan['lanes']:
            path=rel+'match/evidence/cpu'+str(cpu)+'/match.jsonl.gz'
            records=iter(map(json.loads,gzip.decompress(blob(path)).splitlines()))
            assert next(records)['plan_sha256']==score['frozen']['plans'][0]
            for assignment in plan['schedule'][str(cpu)]:
                i=assignment['round']
                g=score['rounds'][i-1]
                name=group+'/'+str(i)
                assert g['cpu']==cpu and name not in timelines and g['fen']==assignment['fen']
                for _ in range(2):
                    a=next(records)
                    assert a['event']=='init' and a['accepted'] and a['ready']['network']==WEIGHT
                b=chess.Board(g['fen'])
                turns=[]
                for ply in range(16,g['plies']+16):
                    e=next(records)
                    r=e['response']
                    assert e['event']=='move' and not e['failure'] and e['ply']==ply and e['pair']==i
                    assert e['engine']==assignment['white' if not ply%2 else 'black']
                    assert not r['fallback'] and e['request']['fen']==b.fen() and b.ply()==ply
                    b.push_uci(r['move'])
                    turns.append(dict(fen=e['request']['fen'],ply=ply,ours=e['engine']==side,
                        ms=e['elapsed_ms'],before=e['before_ms'],**r))
                e=next(records)
                assert e['event']=='game' and e['pair']==i and e['sage_score']==g['score']
                timelines[name]=turns
            assert next(records,None) is None
    assert len(timelines)==720 and sum(map(len,timelines.values()))==77260
    return files,timelines

def one(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)
def adapt(name,s):
    if name=="zsearch.py":
        s=one(s,"""        with objmode(now="f8"):
            now = time.perf_counter()
        if now >= tinfo[0]:""","""        # Recorded node boundary when the diagnostic is enabled.
        if tinfo[1] != 0.0:
            current = float(sinfo[SI_NODES])
        else:
            with objmode(now="f8"):
                now = time.perf_counter()
            current = now
        if current >= tinfo[0]:""")
    elif name=="zengine.py":
        s=one(s,'        self.killers[:] = 0', '''        diag = getattr(self, "replay_limit", None)
        self.tinfo[1] = int(diag is not None)
        self.killers[:] = 0''')
        s=one(s,'            iter_prev = prev_score','''            if diag is not None:
                # Never interrupt a completed iteration. The hard check occurs every 256 nodes.
                self.tinfo[0] = float(diag[0]) if depth > diag[1] else float(1 << 60)
            iter_prev = prev_score''')
        s=one(s,'            if elapsed > limit:', '''            if diag is not None:
                if depth >= diag[1] and int(self.sinfo[zs.SI_NODES]) >= diag[0]:
                    break
            elif elapsed > limit:''')
        s=one(s,'            remaining_ms = max(0.0, (self.tinfo[0] - time.perf_counter()) * 1000.0)', '''            if diag is not None:
                # Cannot reproduce a secondary time allowance from a combined node count.
                self.last_info["rescue_possible"] = True
                return zb.move_to_uci(best_move), best_score, last_depth
            remaining_ms = max(0.0, (self.tinfo[0] - time.perf_counter()) * 1000.0)''')
        s=one(s,'            limit = soft_ms * factor','''            limit = soft_ms * factor
            iterations[-1]['factor'] = factor''')
    ast.parse(s)
    return s

def build(files):
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    assert sha(SF)==JUDGE
    for name,h in files.items():assert sha(SRC/name)==h,name
    TARGET.mkdir(exist_ok=True)
    modules={}
    for name in ('sl_spec.py','zboard.py','zengine.py','zeval.py','zsearch.py','agent.py','zpaired.py','weights.npz'):
        src=SRC/name
        data=adapt(name,src.read_text(encoding='utf8')).encode() if name in ('zengine.py','zsearch.py') else src.read_bytes()
        store(TARGET/name,data)
        modules[name]=sha(TARGET/name)
    return modules
def lock():
    names='PLAN.md sources.json counts.json select.mjs targets.json inputs.py replay.py'.split()
    return {n:sha(R/n) for n in names}
def split():
    jobs=read(R/'targets.json')['jobs']
    counts=read(R/'counts.json')
    assert len(jobs)==counts['histories']==285 and sum(len(g['points']) for g in jobs)==counts['targets']==617
    assert sum(g['cost'] for g in jobs)==counts['estimate']==22500801603
    bins={str(c):[] for c in CPU}
    cost={str(c):0 for c in CPU}
    for j in sorted(jobs,key=lambda g:(-g['cost'],g['id'])):
        k=min(cost,key=cost.get)
        bins[k].append(j['id'])
        cost[k]+=j['cost']
    return bins,cost
def main():
    import chess,numpy,numba,llvmlite
    files,histories=archive()
    modules=build(files)
    assignments,cost=split()
    for j in read(R/'targets.json')['jobs']:
        moves=histories[j['id']]
        assert sum(x['nodes'] for x in moves if x['ours'] and x['ply']<=j['max'])==j['prefix']
        for d in j['points']:
            x=moves[d['ply']-16]
            assert x['ours'] and d['n']==x['nodes'] and d['move']==x['move']
            assert all(v==0 or (x['nodes']<v<=3*x['nodes'] and v%256==0) for v in [d['cap'],d['triple']])
    cache=R/'local'
    cache.mkdir(exist_ok=True)
    for k,ids in assignments.items():
        store(cache/(k+'.gz'),gzip.compress(json.dumps({n:histories[n] for n in ids},sort_keys=True,separators=(',',':')).encode(),compresslevel=2,mtime=0))
    payload=dict(cache={k:sha(cache/(k+'.gz')) for k in assignments},source=files,modules=modules,scripts=lock(),sf=JUDGE,assignments=assignments,nodes=cost,
             chess=chess.__version__,numpy=numpy.__version__,numba=numba.__version__,llvm=llvmlite.__version__,python=sys.version)
    save(R/'lock.json',payload)
    print('Histories',len(histories),'Node estimates',cost,'Lock',sha(R/'lock.json'))
if __name__=='__main__':main()
