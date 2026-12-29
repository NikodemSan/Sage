"""Materialize both packages in clean stages and measure each depth as needed."""
from pathlib import Path
import subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,ARMS,build,read,verify,persist,sha
from report import report

def run(*args):
    subprocess.run([sys.executable,'-B','-u',*args],cwd=R,check=True)

def price(arm):
    lock=build(arm)
    trial=None
    proofs={}
    for k in ARMS:
        p=R/f'cold-{k}-12.json'
        if not p.exists():run('cold.py',k)
        c=read(p)
        assert c['input']==verify([k])==lock and c['under_30_s']
        if k=='base':continue
        if not (R/f'compare-{k}.json').exists():run('compare.py',k)
        if not (R/f'timing-base-{k}.json').exists():run('timing.py','base',k)
        ok=report(k)
        proofs[k]=sha(R/f'report-{k}.json')
        if ok:
            trial=k
            break
    persist(R/'decision.json',dict(lock=lock,control=arm,trial=trial,eligible=trial is not None,proofs=proofs))
    print('Cost decision',trial,flush=True)

if __name__=='__main__':price(sys.argv[1])
