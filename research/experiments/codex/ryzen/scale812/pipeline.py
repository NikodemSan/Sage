"""Single supervisor for preparation, two separate runs and final checks, on Windows."""
import ctypes, hashlib, json, msvcrt, os, sys, subprocess, time, traceback
from pathlib import Path
R=Path(__file__).resolve().parent
os.chdir(R)
F=R/'fast'; D=R/'data'; O=R.parent/'net4-data-rebuild'
state=R/'pipeline.json'; pause=R/'pause.request'
def read(p):return json.loads(p.read_bytes())
def write(p,v):
    q=p.with_suffix('.new')
    q.write_text(json.dumps(v,indent=2,allow_nan=False))
    for i in range(20):
        try:q.replace(p);return
        except PermissionError:time.sleep(.05)
    raise PermissionError(p)
def sha(p):
    with open(p,'rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def stage(name,**kw):
    v=dict(stage=name,supervisor=os.getpid(),updated=time.time(),**kw)
    print(v,flush=True);write(state,v)
def alive(pid):
    if not pid:return False
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.restype=ctypes.c_void_p
    h=k.OpenProcess(0x100000,False,pid)
    if not h:
        if ctypes.get_last_error()==87:return False
        raise ctypes.WinError(ctypes.get_last_error())
    try:return k.WaitForSingleObject(ctypes.c_void_p(h),0)==258
    finally:k.CloseHandle(ctypes.c_void_p(h))
def gate():
    if pause.exists():stage('paused');sys.exit(0)
def child(script,args,log,**env):
    with Path(log).open('ab') as out:
        return subprocess.Popen([sys.executable,'-B','-u',str(script),*args],stdin=subprocess.DEVNULL,stdout=out,stderr=out,
             cwd=R,env={**os.environ,**env},creationflags=subprocess.CREATE_NO_WINDOW)
def inputs():
    base=read(O/'ready.json')
    assert sha(O/'ready.json')=='14e1554ee71e8d108a97e8b01d5e1e86d6c2b5fbbcf9e082e8663859001d7d31'
    for f in ['sl_spec.py','zboard.py','zeval.py','nnue_common.py','weights.npz','parity.py','test.json','check.json']:
        assert sha(f)==base['files'][f],f
    assert sha(O/'fast/ready.json')=='132e45a026469eb302c6c352aca796dc96e92ea0014dd155908ea154cb1d622a'
    for f in ('cache.py','sparse.py','sparse.cu'):
        assert sha(F/f)==read(O/'fast/ready.json')['files'][f],f
    files=['prepare.py','fetch.py','master-binpacks.json','thin.exe','thin.cpp','build.py','audit.py','calibrate.py',
          'train_cuda.py','sl_spec.py','zboard.py','zeval.py','nnue_common.py','weights.npz','parity.py','test.json','check.json',
          'PLAN.md','pipeline.py','assess.py','fast/worker.py','fast/cache.py','fast/sparse.py','fast/sparse.cu','preflight.py']
    return {f:sha(f) for f in files}
def seal():
    assert inputs()==read(R/'source-lock.json')
    m=read(D/'manifest.json'); a=read(R/'audit.json'); blocks=read(F/'blocks.json')
    assert m['positions']==a['train']==811597824 and len(m['train'])==len(blocks)==288
    assert a['manifest']==sha(D/'manifest.json') and a['test']==sha('test.json')
    assert a['train_val_overlap']==a['train_test_overlap']==0 and a['test_rows']==837
    assert sha(D/'3-00.bin')==m['validation']['sha256'] and m['validation']['count']==262144
    assert m['validation']==read(O/'data/manifest.json')['validation']
    for r in m['train']:
        b=blocks[r['file']]
        assert b['source']==r['sha256'] and b['size']==r['count']*72 and r['count']==2818048
        assert (F/'blocks'/b['file']).stat().st_size==b['length']
    files=inputs()
    for f in ('source-lock.json','audit.json','data/manifest.json','fast/blocks.json'):files[f]=sha(f)
    base=read(O/'ready.json')
    lock={k:base[k] for k in ('device','torch','cuda')}
    lock.update(files=files,positions=811597824,arms=[1,4])
    for path in [R/'ready.json',F/'ready.json']:
        if path.parent==F:lock=dict(parent=sha(R/'ready.json'),files={f:sha(F/f) for f in ['worker.py','cache.py','sparse.py','sparse.cu','blocks.json']})
        if path.exists():assert read(path)==lock,'changed after sealing'
        else:write(path,lock)
def prepare():
    if (R/'audit.json').exists():return
    pids=read(R/'workers.json')
    fetch=pids['fetch']; prep=pids['prep']
    def download():
        p=child('fetch.py',['96'],'fetch-restart.log')
        pids['fetch']=p.pid;write(R/'workers.json',pids)
        return p.pid
    if len(list((R/'raw').glob('*.json')))<216 and not alive(fetch):fetch=download()
    if not alive(prep):
        prep=child('prepare.py',[],'prepare-restart.log').pid
        pids['prep']=prep;write(R/'workers.json',pids)
    stage('preparing',prep=prep,fetch=fetch)
    retries=0
    while alive(prep):
        time.sleep(4)
        if not pause.exists() and not alive(fetch) and len(list((R/'raw').glob('*.json')))<216 and retries<2:
            fetch=download();retries+=1;stage('preparing',prep=prep,fetch=fetch)
    gate()
    if not (R/'audit.json').exists():raise RuntimeError('Preparation stopped without an audit. Inspect prepare.err and prepare-restart.log.')
def run():
    assert inputs()==read(R/'source-lock.json')
    gate();prepare();gate()
    stage('sealing');seal()
    stage('preflight')
    assert child('preflight.py',[],'preflight.log').wait()==0,'preflight failed'
    for ep in [1,4]:
        gate()
        dst=F/f'run-{ep}';dst.mkdir(exist_ok=True)
        status=dst/'status.json'
        if (dst/'launch.json').exists() and alive(read(dst/'launch.json')['pid']):raise RuntimeError('Worker is still active')
        if not status.exists() or read(status)['state']!='complete':
            mode='resume' if (dst/'resume.pt').exists() else 'start'
            p=child('fast/worker.py',[mode],dst/'training.log',SAGE_SCALE_EPOCHS=str(ep))
            write(dst/'launch.json',dict(pid=p.pid,launched=time.time(),mode=mode))
            stage('training',epochs=ep,pid=p.pid)
            code=p.wait()
            if code or not status.exists():raise RuntimeError(f'Arm {ep} failed. Inspect training.log')
            if read(status)['state']=='paused':gate()
            assert read(status)['state']=='complete'
        gate()
        stage('checking',epochs=ep)
        if child('assess.py',[str(ep)],dst/'verification.log').wait():raise RuntimeError(f'Arm {ep} audit failed')
        assert read(dst/'verified.json')['steps']==49536*ep
    stage('complete',results='fast/run-4/verified.json')
def status():
    s=read(state) if state.exists() else {}
    print(s)
    print('Extra downloads',len(list((R/'raw').glob('*.json'))),'of 216. Verified blocks',len(list(D.glob('?-??.json'))),'of 288.')
    for ep in (1,4):
        path=F/f'run-{ep}'/'status.json'
        if path.exists():print(path.parent.name,read(path))
    if pause.exists():print('Pause requested.')
def main():
    action=sys.argv[1]
    if action=='status':return status()
    if action=='freeze':
        assert not (R/'source-lock.json').exists()
        write(R/'source-lock.json',inputs());return
    if action=='pause':
        pause.touch()
        deadline=time.time()+180
        while state.exists() and alive(read(state)['supervisor']) and time.time()<deadline:time.sleep(.5)
        status()
        if not state.exists() or read(state)['stage'] not in ('paused','complete'):raise RuntimeError('Pause not confirmed. Check logs.')
        print('Stopped. Downloads may continue.');return
    if action=='resume':
        if state.exists() and alive(read(state)['supervisor']):raise SystemExit('Already active')
        if state.exists() and read(state)['stage']=='complete':raise SystemExit('Already complete')
        pause.unlink(missing_ok=True)
        p=child('pipeline.py',['run'],'pipeline.log')
        print('Restarted supervisor',p.pid);return
    assert action=='run'
    with open('supervisor.lock','a+b') as f:
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:run()
        except Exception as e:
            traceback.print_exc();stage('failed',error=str(e));raise
if __name__=='__main__':main()
