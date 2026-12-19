"""Windows gaming-mode controller. Controls only its own worker."""
import ctypes as c, time, subprocess, json, os, sys, traceback
from pathlib import Path
R=Path(__file__).resolve().parent
os.chdir(R)
k=c.WinDLL('kernel32',use_last_error=True)
P=c.c_void_p
k.CreateJobObjectW.restype=P
k.OpenProcess.restype=P
def check(ok):
    if not ok: raise c.WinError(c.get_last_error())
def snapshot():
    tm=[c.c_ulonglong() for _ in range(3)]
    check(k.GetSystemTimes(*[c.byref(t) for t in tm]))
    mem=(c.c_ulonglong*8)()
    mem[0]=64
    check(k.GlobalMemoryStatusEx(c.byref(mem)))
    return tm[0].value,tm[1].value+tm[2].value,mem[2]//1048576
def rate(x):
    data=(c.c_uint32*2)(5,x)
    check(k.SetInformationJobObject(job,15,data,8))
    test=(c.c_uint32*2)()
    check(k.QueryInformationJobObject(job,15,test,8,None))
    assert list(test)==[5,x]
def record(state,**kw):
    data=dict(utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),supervisor=os.getpid(),state=state,**kw)
    Path('state.tmp').write_text(json.dumps(data))
    Path('state.tmp').replace('state.json')
def run():
    global job
    check(k.SetPriorityClass(P(-1),64))
    job=P(k.CreateJobObjectW(None,None))
    check(job.value)
    # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, extended limits on Win64
    limits=(c.c_ubyte*144)()
    c.c_uint32.from_buffer(limits,16).value=0x2000
    check(k.SetInformationJobObject(job,9,limits,144))
    rate(100)
    end=time.monotonic()+3*3600
    a,b,free=snapshot()
    cpu=0
    good=0
    while good<2:
        record('waiting for headroom',freeMiB=free,cpu=cpu)
        time.sleep(2)
        i,t,free=snapshot()
        cpu=round(100*(1-(i-a)/max(t-b,1)))
        a,b=i,t
        good=good+1 if free>=2550 and cpu<75 else 0
        if time.monotonic()>end or Path('STOP').exists():
            record('stopped before launch')
            return
    with open('worker.log','a',encoding='utf8') as out:
        worker=subprocess.Popen([sys.executable.replace('pythonw.exe','python.exe'),'-B','-u','worker.py'],
            stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.IDLE_PRIORITY_CLASS|subprocess.CREATE_NO_WINDOW)
        try:
            proc=P(k.OpenProcess(0x0101,0,worker.pid))
            check(proc.value)
            check(k.AssignProcessToJobObject(job,proc))
            check(k.CloseHandle(proc))
            worker.stdin.write(b'go\n')
            worker.stdin.close()
            cap=100
            last=0
            while worker.poll() is None:
                i,t,free=snapshot()
                if t>b:cpu=round(100*(1-(i-a)/(t-b)))
                a,b=i,t
                if free<1450 or time.monotonic()>end or Path('STOP').exists():
                    record('stopped by guard',freeMiB=free,cpu=cpu)
                    return
                if cap==100 and (cpu>=80 or free<1900):
                    cap=10
                    rate(cap)
                    Path('PAUSE').touch()
                elif cap==10 and cpu<70 and free>=2150:
                    cap=100
                    rate(cap)
                    Path('PAUSE').unlink(missing_ok=True)
                if time.monotonic()-last>15:
                    record('running' if cap==100 else 'throttled',worker=worker.pid,freeMiB=free,cpu=cpu,cap_pct=cap/100)
                    last=time.monotonic()
                time.sleep(2)
            record('finished' if worker.returncode==0 else 'failed',code=worker.returncode)
        finally:
            if worker.poll() is None:worker.terminate()
if __name__=='__main__':
    try:run()
    except BaseException:
        record('controller failed',error=traceback.format_exc())
        raise

