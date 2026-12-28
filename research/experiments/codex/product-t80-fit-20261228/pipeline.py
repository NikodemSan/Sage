import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
"""Offline 1024 paired activation. Default command is status."""
from pathlib import Path
import ctypes, hashlib, json, msvcrt, os, shutil, subprocess, sys, time, traceback

ROOT=Path(__file__).resolve().parent
FAST=ROOT/'fast'
RUN=FAST/'run-4'
STATE=ROOT/'pipeline.json'
PAUSE=ROOT/'pause.request'
os.chdir(ROOT)

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage(name,**values):
    row=dict(state=name,updated=time.time(),supervisor=os.getpid(),**values)
    temp=STATE.with_suffix('.tmp')
    temp.write_text(json.dumps(row,indent=2))
    for _ in range(30):
        try:
            temp.replace(STATE)
            break
        except PermissionError:time.sleep(.05)
    else:raise OSError('could not replace status')
    print(row,flush=True)

def check():
    if not __debug__:raise RuntimeError('Enable assertions')
    lock=read(ROOT/'ready.json')
    fast=read(FAST/'ready.json')
    assert fast['parent']==sha(ROOT/'ready.json')
    for base,items in [(ROOT,lock),(FAST,fast)]:
        for rel,h in items['files'].items():
            assert sha(base/rel)==h,rel
    assert read(ROOT/'cache-check.json')['shards']==288
    directory=ROOT.parent/'net4-scale812/fast/blocks'
    for row in read(FAST/'blocks.json').values():
        source=ROOT.parent/'net4-product-t80-data/private/blocks' if row['file'].startswith('t80-') else directory
        assert (source/row['file']).stat().st_size==row['length']
    assert shutil.disk_usage(ROOT).free>2**30
    assert read(ROOT/'preflight.json')['steps']==0
    return sha(FAST/'ready.json')+'-epochs-4'

def status():
    print(read(STATE) if STATE.exists() else 'Prepared. Awaiting start.')
    if (RUN/'status.json').exists():
        state=read(RUN/'status.json')
        print({k:state[k] for k in ('state','step','total','epoch','loss','positions_per_second','seconds_left','updated') if k in state})
    if PAUSE.exists():print('Pause requested')

def child(script,args,log):
    with (RUN/log).open('ab') as output:
        p=subprocess.Popen([sys.executable,'-B','-u',script,*args],cwd=ROOT,
            stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
        stage('training' if script=='fast/worker.py' else 'checking',child=p.pid,script=script)
        code=p.wait()
        if code:raise RuntimeError(f'{script} exited with {code}. See {log}')

def work(mode):
    if mode not in ('start','resume'):raise ValueError(mode)
    key=check()
    if mode=='start':
        if STATE.exists() or RUN.exists() or PAUSE.exists():raise RuntimeError('Fresh start requires a clean directory')
        RUN.mkdir()
    else:
        if not STATE.exists() or read(STATE)['state']=='complete':raise RuntimeError('No interrupted job')
        if not (RUN/'resume.pt').exists():raise RuntimeError('No saved checkpoint')
        PAUSE.unlink(missing_ok=True)
    stage('checking_inputs',lock=key)
    try:
        if not ctypes.windll.kernel32.SetThreadExecutionState(0x80000001):
            raise RuntimeError('Could not request wakefulness while working')
        s=read(RUN/'status.json') if (RUN/'status.json').exists() else {}
        if s.get('state')!='complete':
            child('fast/worker.py',[mode],'training.log')
            s=read(RUN/'status.json')
        if s['state']=='paused':
            stage('paused',step=s['step'])
            return
        assert s['state']=='complete' and s['lock']==key and s['step']==198144
        child('assess.py',['4'],'verification.log')
        child('deltas.py',['fast/run-4/epoch-4.npz','fast/run-4/deltas.json'],'verification.log')
        audit=read(RUN/'verified.json')
        delta=read(RUN/'deltas.json')
        assert audit['lock']==key and audit['steps']==198144 and delta['compared']['legal']==23859
        assert delta['weights']==audit['exports']['epoch-4.npz']==sha(RUN/'epoch-4.npz')
        assert set(audit['scores'])=={'incumbent','mixed'}
        assert delta['direct']['queries']==25541
        assert all(x['exact']==837 for x in audit['scores'].values())
        stage('complete',weights=delta['weights'],report='fast/run-4/verified.json')
    except BaseException:
        stage('failed')
        raise
    finally:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

def main():
    args=sys.argv[1:] or ['status']
    if args==['status']:return status()
    if args==['check']:
        print('Verified lock',check())
        sys.path.insert(0,str(FAST))
        import worker as w
        assert w.check_lock()==check()
        assert w.R==RUN and w.t.EPOCHS==4
        print(w.t.hardware())
        net=w.sparse.model_class(w.t.nc.SageNet,'fused')(kb=8,hidden=1024).cuda()
        v=w.torch.from_numpy(w.t.read_block(w.t.read(w.t.D/'manifest.json')['validation'])[:,4:].copy()).cuda()
        assert w.t.validate(net,w.sparse.FastInputs(w.t),v)==read(ROOT/'preflight.json')['scratch_init_loss']
        print('Validation at initialization verified. No optimizer update.')
        return status()
    if args==['pause']:
        if not STATE.exists() or read(STATE)['state'] not in ('checking_inputs','training'):
            return status()
        PAUSE.touch()
        print('Pause requested. Wait for paused status before shutdown.')
        return
    if args in (['start'],['resume']):
        check()
        if args==['start'] and (STATE.exists() or RUN.exists() or PAUSE.exists()):raise RuntimeError('Job already exists')
        if args==['resume'] and (not STATE.exists() or read(STATE)['state']=='complete' or not (RUN/'resume.pt').exists()):
            raise RuntimeError('No recoverable run')
        with (ROOT/'pipeline.log').open('ab') as log:
            p=subprocess.Popen([sys.executable,'-B','-u',__file__,'_worker',args[0]],cwd=ROOT,
                stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
        print('Supervisor PID',p.pid)
        for _ in range(100):
            if p.poll() is not None:raise RuntimeError('Check pipeline.log')
            if STATE.exists() and read(STATE)['supervisor']==p.pid:
                return status()
            time.sleep(.1)
        raise RuntimeError('Check pipeline status before any further action')
    if len(args)==2 and args[0]=='_worker':
        with (ROOT/'supervisor.lock').open('a+b') as f:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            work(args[1])
        return
    raise SystemExit('Use check, status, start, pause or resume')
if __name__=='__main__':main()
