"""Clock sensitivity only. Hold elapsed/soft ratio fixed, including iteration overshoot."""
from pathlib import Path
from statistics import mean
import json,hashlib,subprocess
R=Path(__file__).resolve().parent
pin='5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38'
src=subprocess.check_output(['git','-C',str(R.parent.parent/'Sage'),'show',pin+':sage_epyc/zengine.py']).decode()
exec(src[src.index('TM_MOVES_BASE ='):])
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
logs={}
games=[]
for name in ['net4-pawn-key-v9-120p05','net4-occupancy-v9-120p05']:
    d=R.parent/name/'evidence'
    for lane in read(d/'SUMMARY.json')['lanes']:
        p=d/f"cpu{lane['cpu']}/match.jsonl"
        logs[name+'/'+p.parent.name]=sha(p)
        assert sha(p)==lane['hashes'][p.name]
        rows=[]
        for r in map(json.loads,p.read_bytes().splitlines()):
            if r['event']=='move' and r['engine']=='pin':rows.append(r)
            if r['event']=='game':
                if rows:games.append(rows)
                rows=[]
assert len(games)==96
def project(rows,boost,cut):
    left=120000
    delta=[]
    for turn,r in enumerate(rows[:40],1):
        orig=budget(int(r['before_ms']),500,r['ply'])[0]
        soft,hard=budget(int(left),500,r['ply'])
        factor=1+boost*min(1,max(0,(15-turn)/5))-cut*(21<=turn<=35)
        if left<15000:factor=1
        ms=min(hard,r['elapsed_ms']*soft*factor/orig)
        left+=500-ms
        delta.append((r['after_ms']-left)/1000)
    return delta
out={}
for boost,cut in [(0,0),(.30,0),(.30,.06),(.30,.10),(.30,.12)]:
    curves=[project(rows,boost,cut) for rows in games]
    out[f'{boost}/{cut}']={n:round(mean(s[n-1] for s in curves if len(s)>=n),3) for n in [10,15,20,30,35,40]}
print(out)
with (R/'projection.json').open('x') as f:json.dump(dict(archived_lanes=logs,seconds=out),f,indent=2)
