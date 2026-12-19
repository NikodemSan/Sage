"""Run post-training checks once. Does not launch a match."""
from pathlib import Path
import json,sys,subprocess,os,time
root=Path(__file__).resolve().parent
os.chdir(root)
end=time.monotonic()+450
while True:
    status=json.loads(Path('fast/run/status.json').read_bytes())
    if status['state']=='complete':break
    assert status['state'] in ('running','validated') and time.monotonic()<end,status
    time.sleep(8)
def check(*args,python=sys.executable):
    print(time.ctime(),args,flush=True)
    subprocess.run([python,'-B',*args],check=True)
check('assessment/prepare.py')
check('assessment/check_run.py',python=root.parent/'net4-data-rebuild/.venv/Scripts/python.exe')
check('assessment/deltas.py')
check('assessment/screen.py')
check('assessment/analyse.py')
check('referee.py')
check('runner.py','freeze','engines','evidence')
check('check_summary.py')
check('launch_check.py','preflight')
print('Preflight completed.',flush=True)
