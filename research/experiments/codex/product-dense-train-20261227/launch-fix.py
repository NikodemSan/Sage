"""Create a fresh run after the embedded Python interpreter omitted the script folder."""
from pathlib import Path
import hashlib
from subprocess import run
import sys
R=Path(__file__).resolve().parent
F=R.parent/'net4-product-dense-fit'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,a,b):
    assert s.count(a)==1
    return s.replace(a,b)

def main():
    assert __debug__ and not F.exists()
    assert sha(R/'adapt.py')=='2c98a23caaedb28fc56973db5ad66052d4a1540bc573fa67eb161bd061d76cac'
    assert sha(R/'PLAN.md')=='600b69e6999b18c58b9bfb3bacb174f599723f056277e14a73417d64f4c93a60'
    F.mkdir()
    for k in ('PLAN.md','REPLAY.md','seal.py','preflight.py','dense_train.py','cache-check.json'):
        with (F/k).open('xb') as f:f.write((R/k).read_bytes())
    code=(R/'adapt.py').read_text(encoding='utf8')
    code=once(code,"'fast/blocks.json','fast/worker.py','fast/cache.py'","'fast/blocks.json','fast/cache.py'")
    code=once(code,'def cuda(s):',"""def worker(s):
    return once(s,'sys.path.insert(0,str(H.parent))',
                'sys.path.insert(0,str(H))\\\\n'+'sys.path.insert(0,str(H.parent))')

def cuda(s):""".replace('\\\\n','\\n'))
    code=once(code,"changes={'fast/sparse.py':sparse","changes={'fast/worker.py':worker,'fast/sparse.py':sparse")
    compile(code,'adapt.py','exec')
    with (F/'adapt.py').open('xb') as f:f.write(code.encode())
    run([sys.executable,'-B','adapt.py'],cwd=F,check=True)
    diff=b'sys.path.insert(0,str(H))\n'
    generated=(F/'fast/worker.py').read_bytes()
    assert generated.count(diff)==1 and generated.replace(diff,b'')==(R/'fast/worker.py').read_bytes()
    for n in ('fast/cache.py','fast/sparse.py','fast/sparse.cu','nnue_common.py','dense_train.py','train_cuda.py'):
        assert sha(F/n)==sha(R/n)
    print('Only execution change is the worker import path.',sha(F/'fast/worker.py'))
if __name__=='__main__':main()
