"""Windows launcher. Default dry-run. Pause uses a durable stop request, resume restores Adam."""
import argparse,json,os,time,subprocess,sys,shutil,hashlib,msvcrt
from pathlib import Path
H=Path(__file__).resolve().parent
ROOT=H.parent
sys.path.insert(0,str(ROOT))
from launch import alive,digest
R=H/'run'
PAUSE=R/'pause.request'
def read(path):
    return json.loads(path.read_bytes())
def status():
    if not (R/'status.json').exists():return {}
    return read(R/'status.json')
def running():
    return (R/'launch.json').exists() and alive(read(R/'launch.json')['pid'])
def dry():
    assert not (ROOT/'run').exists(),'Original trainer already used, check first'
    info=read(H/'ready.json')
    assert digest(ROOT/'ready.json')==info['parent']
    for base,lock in [(H,info),(ROOT,read(ROOT/'ready.json'))]:
        for f,h in lock['files'].items():
            if digest(base/f)!=h:raise RuntimeError('Changed since preflight '+f)
    blocks=read(H/'blocks.json')
    for rec in read(ROOT/'data/manifest.json')['train']:
        item=blocks[rec['file']]
        assert item['source']==rec['sha256'] and (ROOT.parent/'net4-data-rebuild/fast/blocks'/item['file']).stat().st_size==item['length']
    assert shutil.disk_usage(H).free>2**31
    assert (ROOT.parent/'net4-data-rebuild/.venv/Scripts/python.exe').is_file()
def request():
    if not running():
        print('Worker is stopped.',status().get('state','No training run yet.'))
        return
    PAUSE.touch()
    print('Pause requested. Waiting for the saved checkpoint and GPU release...',flush=True)
    deadline=time.monotonic()+120
    while running() and time.monotonic()<deadline:time.sleep(.25)
    s=status()
    if not running() and s.get('state') in ('paused','complete'):
        print(f"{s['state'].capitalize()} at batch {s['step']} of {s['total']}. Worker stopped.")
    else:raise SystemExit('Pause not confirmed. Check status and training.log before shutting down.')
def launch(resume):
    dry()
    if resume:
        if running():raise SystemExit('Worker already active.')
        if status().get('state')=='complete':raise SystemExit('Already complete.')
        if not (R/'resume.pt').exists():raise SystemExit('No checkpoint to resume.')
        PAUSE.unlink(missing_ok=True)
    else:R.mkdir()
    cmd=[str(ROOT.parent/'net4-data-rebuild/.venv/Scripts/python.exe'),'-B','-u',str(H/'worker.py'),'resume' if resume else 'start']
    flags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_BREAKAWAY_FROM_JOB
    with (R/'training.log').open('ab') as out:
        p=subprocess.Popen(cmd,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=out,creationflags=flags)
    tmp=R/'launch.tmp'
    tmp.write_text(json.dumps(dict(pid=p.pid,launched=time.time(),mode=cmd[-1])))
    tmp.replace(R/'launch.json')
    print('Launching',cmd[-1],p.pid,'- use Status to check progress.',flush=True)
def main():
    ap=argparse.ArgumentParser()
    g=ap.add_mutually_exclusive_group()
    for mode in ('start','resume','pause','status'):g.add_argument('--'+mode,action='store_true')
    args=ap.parse_args()
    if args.status:
        print('Worker active' if running() else 'Worker stopped')
        print(json.dumps(status(),indent=2))
    elif args.pause:
        with (H/'control.lock').open('a+b') as lock:
            msvcrt.locking(lock.fileno(),msvcrt.LK_LOCK,1)
            request()
    elif args.start or args.resume:
        with (H/'control.lock').open('a+b') as lock:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            launch(args.resume)
    else:
        dry()
        print('Optimised dry run passed. No training started.')
if __name__=='__main__':main()
