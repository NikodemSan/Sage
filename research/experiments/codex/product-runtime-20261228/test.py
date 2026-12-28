from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import R,ARMS,verify,read,sha
import subprocess

def run(*args):
    subprocess.run([sys.executable,'-B','-u',*args],cwd=R,check=True)
if __name__=='__main__':
    assert __debug__ and sys.version_info[:3]==(3,12,10)
    lock=verify()
    for a in ARMS:
        dst=R/f'cold-{a}-12.json'
        if not dst.exists():run('cold.py',a)
        data=read(dst)
        assert data['input']==lock and data['check']==['e2e4',41,10,14973]
        assert data['consecutive']==read(R/'cold-base-12.json')['consecutive']
        assert data['under_30_s'] and max(data['memory'].values())<2e9
    for a in ('base','trial'):
        dst=R/f'oracle-{a}-12.json'
        if not dst.exists():run('oracle.py',a)
        d=read(dst)
        assert d['lock']==lock and d['data']==read(R/'oracle-base-12.json')['data']
    for a in ('base','frame','packed'):
        if not (R/f'timing-{a}-trial.json').exists():run('timing.py',a,'trial')
    run('summary.py')
    if read(R/'combined.json')['eligible']:sys.exit(0)
    if not (R/'timing-base-frame.json').exists():run('timing.py','base','frame')
    run('summary.py','fallback')
