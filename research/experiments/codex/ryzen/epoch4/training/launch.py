"""One-shot detached Windows launcher. Default checks only. Run with --start after consent."""
import argparse,json,sys,subprocess,os,time,hashlib,ctypes,shutil
from pathlib import Path
R=Path(__file__).resolve().parent
os.chdir(R)
run=R/'run'
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def alive(pid):
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.restype=ctypes.c_void_p
    h=k.OpenProcess(0x100000,False,pid)
    if not h:
        if ctypes.get_last_error()==87:return False
        raise ctypes.WinError(ctypes.get_last_error())
    try:return k.WaitForSingleObject(ctypes.c_void_p(h),0)==258
    finally:k.CloseHandle(ctypes.c_void_p(h))
def main():
    ap=argparse.ArgumentParser()
    g=ap.add_mutually_exclusive_group()
    g.add_argument('--start',action='store_true')
    g.add_argument('--resume',action='store_true')
    g.add_argument('--probe',action='store_true')
    args=ap.parse_args()
    venv=R/'.venv/Scripts/python.exe'
    if not args.probe:
        lock=json.loads(Path('ready.json').read_text())
        for f,h in lock['files'].items():
            if digest(f)!=h:raise RuntimeError('Preflight hash mismatch '+f)
        for rec in json.loads(Path('data/manifest.json').read_text())['train']:
            if (R/'data'/rec['file']).stat().st_size!=rec['count']*80:raise RuntimeError(rec['file'])
        if shutil.disk_usage(R).free<2**31:raise RuntimeError('Insufficient checkpoint space')
        if not args.start and not args.resume:
            print('Dry run passed. No training started.')
            return
    if args.probe:
        command=[str(venv),'-B','-u','train_cuda.py','check']
        log=R/'probe.log'
    else:
        if args.resume:
            if not (run/'resume.pt').exists():raise RuntimeError('No checkpoint')
            last=json.loads((run/'launch.json').read_text())
            if alive(last['pid']):raise RuntimeError('Job still running')
            if json.loads((run/'status.json').read_text())['state']=='complete':raise RuntimeError('Already completed')
        else:
            run.mkdir()
        command=[str(venv),'-B','-u','train_cuda.py','resume' if args.resume else 'start']
        log=run/'training.log'
    flags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_BREAKAWAY_FROM_JOB
    with log.open('ab' if not args.probe else 'wb') as out:
        proc=subprocess.Popen(command,cwd=R,stdin=subprocess.DEVNULL,stdout=out,stderr=out,creationflags=flags)
    data=dict(pid=proc.pid,launched=time.time(),mode=command[-1],log=log.name)
    (R/'probe-launch.json' if args.probe else run/'launch.json').write_text(json.dumps(data))
    print(json.dumps(data))
if __name__=='__main__':main()
